"""Excepciones de dominio y respuestas HTTP consistentes."""

import logging

from fastapi import FastAPI, Request, status
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.observability import current_trace_id

logger = logging.getLogger("distribu-stock.exceptions")


class DomainError(Exception):
    """Error esperado que puede comunicarse al consumidor de la API."""

    status_code = status.HTTP_400_BAD_REQUEST
    code = "DOMAIN_ERROR"

    def __init__(self, message: str):
        self.message = message
        super().__init__(message)


class NotFoundError(DomainError):
    status_code = status.HTTP_404_NOT_FOUND
    code = "NOT_FOUND"


class ConflictError(DomainError):
    status_code = status.HTTP_409_CONFLICT
    code = "CONFLICT"


class InsufficientStockError(ConflictError):
    code = "INSUFFICIENT_STOCK"


class AuthenticationError(DomainError):
    status_code = status.HTTP_401_UNAUTHORIZED
    code = "AUTHENTICATION_REQUIRED"


class AuthorizationError(DomainError):
    status_code = status.HTTP_403_FORBIDDEN
    code = "FORBIDDEN"


class PaymentError(DomainError):
    status_code = status.HTTP_402_PAYMENT_REQUIRED
    code = "PAYMENT_REJECTED"


class AmountLimitError(DomainError):
    """Evita que un total exceda la precision de las columnas monetarias."""

    status_code = status.HTTP_422_UNPROCESSABLE_ENTITY
    code = "AMOUNT_LIMIT_EXCEEDED"


class SimulatedFailureError(DomainError):
    """Fallo controlado usado exclusivamente para demostrar atomicidad."""

    status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
    code = "SIMULATED_FAILURE"


def error_payload(code: str, message: str, **extra: object) -> dict:
    """Formato comun para que los clientes no dependan de mensajes sueltos."""

    payload = {
        "error": {
            "code": code,
            "message": message,
            "trace_id": current_trace_id(),
        }
    }
    if extra:
        payload["error"].update(extra)
    return payload


def register_exception_handlers(app: FastAPI) -> None:
    """Registra el manejo centralizado de errores de negocio y del sistema."""

    @app.exception_handler(DomainError)
    async def domain_error_handler(_request: Request, exc: DomainError):
        level = logging.ERROR if exc.status_code >= 500 else logging.WARNING
        logger.log(
            level,
            "Error de negocio controlado",
            extra={
                "event": "domain.error",
                "error_type": type(exc).__name__,
                "error_code": exc.code,
                "http_status_code": exc.status_code,
            },
        )
        headers = {"WWW-Authenticate": "Bearer"} if exc.status_code == 401 else None
        return JSONResponse(
            status_code=exc.status_code,
            content=error_payload(exc.code, exc.message),
            headers=headers,
        )

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(_request: Request, exc: RequestValidationError):
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content=jsonable_encoder(
                error_payload(
                    "VALIDATION_ERROR",
                    "Los datos enviados no cumplen el contrato.",
                    details=exc.errors(),
                )
            ),
        )

    @app.exception_handler(StarletteHTTPException)
    async def http_error_handler(_request: Request, exc: StarletteHTTPException):
        return JSONResponse(
            status_code=exc.status_code,
            content=error_payload("HTTP_ERROR", str(exc.detail)),
            headers=exc.headers,
        )

    @app.exception_handler(Exception)
    async def unexpected_error_handler(_request: Request, exc: Exception):
        logger.exception(
            "Error interno no controlado",
            extra={"event": "system.error", "error_type": type(exc).__name__},
        )
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=error_payload(
                "INTERNAL_ERROR",
                "Ocurrio un error interno. La transaccion fue revertida.",
            ),
        )
