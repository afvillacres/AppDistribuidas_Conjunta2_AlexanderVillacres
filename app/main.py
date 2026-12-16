"""Punto de entrada de la API DistribuStock."""

import logging
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response
from opentelemetry import metrics
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from sqlalchemy import text

from app.api.auth_routes import router as auth_router
from app.api.order_routes import router as order_router
from app.api.product_routes import router as product_router
from app.config import settings
from app.database import SessionLocal, engine
from app.exceptions import register_exception_handlers
from app.frontend import configure_frontend
from app.observability import (
    current_trace_id,
    init_observability,
    instrument_database,
    shutdown_observability,
)
from app.seed import initialize_database

init_observability()
logger = logging.getLogger("distribu-stock.http")
meter = metrics.get_meter("distribu-stock.http")

http_requests_counter = meter.create_counter(
    "http.requests",
    unit="{request}",
    description="Solicitudes HTTP procesadas",
)
http_duration_histogram = meter.create_histogram(
    "http.request.duration",
    unit="ms",
    description="Duracion de solicitudes HTTP",
)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    initialize_database()
    logger.info(
        "API iniciada",
        extra={"event": "service.started", "environment": settings.app_env},
    )
    yield
    logger.info("API detenida", extra={"event": "service.stopped"})
    shutdown_observability()


app = FastAPI(
    title="DistribuStock API",
    description=(
        "Sistema academico de pedidos e inventario con SOLID, ACID, "
        "autenticacion y observabilidad."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

register_exception_handlers(app)
configure_frontend(app)
FastAPIInstrumentor.instrument_app(
    app,
    excluded_urls="health,docs,openapi.json",
)
instrument_database(engine)


@app.middleware("http")
async def request_observability_middleware(request: Request, call_next):
    """Registra latencia, estado y trace_id de cada solicitud."""

    if (
        request.url.path in {"/", "/health", "/docs", "/openapi.json"}
        or request.url.path.startswith("/assets/")
    ):
        return await call_next(request)

    started = time.perf_counter()
    status_code = 500
    try:
        response: Response = await call_next(request)
        status_code = response.status_code
        return response
    finally:
        duration_ms = (time.perf_counter() - started) * 1000
        route = request.scope.get("route")
        # Las rutas no encontradas se agrupan para no crear una serie de
        # Prometheus por cada URL arbitraria solicitada.
        route_path = getattr(route, "path", "") or "__unmatched__"
        attributes = {
            "http.method": request.method,
            "http.route": route_path,
            "http.status_code": str(status_code),
        }
        http_requests_counter.add(1, attributes)
        http_duration_histogram.record(duration_ms, attributes)
        level = (
            logging.ERROR
            if status_code >= 500
            else logging.WARNING
            if status_code >= 400
            else logging.INFO
        )
        logger.log(
            level,
            "Solicitud HTTP finalizada",
            extra={
                "event": "http.request",
                "http_method": request.method,
                "http_path": request.url.path,
                "http_route": route_path,
                "http_status_code": status_code,
                "duration_ms": round(duration_ms, 2),
                "trace_id_context": current_trace_id(),
            },
        )


@app.get("/health", tags=["Sistema"])
def health():
    """Comprueba la API y su dependencia critica, PostgreSQL."""

    try:
        with SessionLocal() as session:
            session.execute(text("SELECT 1"))
    except Exception:
        logger.exception(
            "Healthcheck sin conexion a PostgreSQL",
            extra={"event": "health.database_error"},
        )
        return JSONResponse(
            status_code=503,
            content={
                "status": "degraded",
                "service": "distribu-stock-api",
                "database": "unavailable",
            },
        )

    return {
        "status": "ok",
        "service": "distribu-stock-api",
        "version": "1.0.0",
        "environment": settings.app_env,
        "database": "ok",
    }


app.include_router(auth_router)
app.include_router(product_router)
app.include_router(order_router)
