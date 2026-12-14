"""Configuracion de los tres pilares de observabilidad.

El modulo reutiliza el patron de la practica de tienda distribuida:
OpenTelemetry recibe logs, metricas y trazas, y los exporta por OTLP al
contenedor Grafana LGTM. Los logs tambien se escriben en stdout para que
`docker compose logs` siga siendo util durante la defensa.
"""

from __future__ import annotations

import json
import logging
import os
import socket
from dataclasses import dataclass
from datetime import datetime, timezone

from opentelemetry import metrics, trace
from opentelemetry.exporter.otlp.proto.http.log_exporter import OTLPLogExporter
from opentelemetry.exporter.otlp.proto.http.metric_exporter import OTLPMetricExporter
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.instrumentation.logging import LoggingInstrumentor
from opentelemetry.instrumentation.logging.handler import LoggingHandler
from opentelemetry.instrumentation.sqlalchemy import SQLAlchemyInstrumentor
from opentelemetry.sdk.logs import LoggerProvider
from opentelemetry.sdk.logs.export import BatchLogRecordProcessor
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor

from app.config import settings

SERVICE_NAME = "distribu-stock-api"


def _signal_endpoint(signal: str) -> str:
    """Construye el endpoint OTLP HTTP especifico para cada senal."""

    endpoint = settings.otel_exporter_otlp_endpoint.rstrip("/")
    if endpoint.endswith(f"/v1/{signal}"):
        return endpoint
    return f"{endpoint}/v1/{signal}"


def current_trace_id() -> str:
    """Obtiene el trace_id activo para correlacionar errores, logs y trazas."""

    span_context = trace.get_current_span().get_span_context()
    if not span_context.is_valid:
        return ""
    return f"{span_context.trace_id:032x}"


class JsonFormatter(logging.Formatter):
    """Serializa cada evento como JSON e incluye contexto de negocio."""

    reserved_keys = {
        "name",
        "msg",
        "args",
        "levelname",
        "levelno",
        "pathname",
        "filename",
        "module",
        "exc_info",
        "exc_text",
        "stack_info",
        "lineno",
        "funcName",
        "created",
        "msecs",
        "relativeCreated",
        "thread",
        "threadName",
        "processName",
        "process",
        "taskName",
        "message",
        "asctime",
        "otelSpanID",
        "otelTraceID",
        "otelTraceSampled",
        "otelServiceName",
    }

    def format(self, record: logging.LogRecord) -> str:
        span_context = trace.get_current_span().get_span_context()
        trace_id = (
            f"{span_context.trace_id:032x}" if span_context.is_valid else ""
        )
        span_id = f"{span_context.span_id:016x}" if span_context.is_valid else ""
        record_trace_id = getattr(record, "otelTraceID", "") or ""
        record_span_id = getattr(record, "otelSpanID", "") or ""
        if record_trace_id and not record_trace_id.strip("0"):
            record_trace_id = ""
        if record_span_id and not record_span_id.strip("0"):
            record_span_id = ""

        payload = {
            "timestamp": datetime.now(timezone.utc)
            .isoformat(timespec="milliseconds")
            .replace("+00:00", "Z"),
            "level": record.levelname,
            "service": SERVICE_NAME,
            "environment": settings.app_env,
            "logger": record.name,
            "message": record.getMessage(),
            "trace_id": trace_id or record_trace_id,
            "span_id": span_id or record_span_id,
        }

        for key, value in record.__dict__.items():
            if key in self.reserved_keys or key.startswith("_") or key in payload:
                continue
            try:
                json.dumps(value)
                payload[key] = value
            except TypeError:
                payload[key] = str(value)

        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False, default=str)


@dataclass
class Telemetry:
    tracer_provider: TracerProvider
    meter_provider: MeterProvider
    logger_provider: LoggerProvider


_telemetry: Telemetry | None = None


def init_observability() -> Telemetry:
    """Inicializa trazas, metricas y logs una sola vez por proceso."""

    global _telemetry
    if _telemetry is not None:
        return _telemetry

    resource = Resource.create(
        {
            "service.name": SERVICE_NAME,
            "service.version": "1.0.0",
            "service.namespace": "distribu-stock",
            "service.instance.id": socket.gethostname(),
            "deployment.environment.name": settings.app_env,
        }
    )

    tracer_provider = TracerProvider(resource=resource)
    tracer_provider.add_span_processor(
        BatchSpanProcessor(
            OTLPSpanExporter(endpoint=_signal_endpoint("traces"), timeout=10),
            schedule_delay_millis=1000,
        )
    )
    trace.set_tracer_provider(tracer_provider)

    metric_reader = PeriodicExportingMetricReader(
        OTLPMetricExporter(endpoint=_signal_endpoint("metrics"), timeout=10),
        export_interval_millis=settings.otel_metric_export_interval_ms,
    )
    meter_provider = MeterProvider(resource=resource, metric_readers=[metric_reader])
    metrics.set_meter_provider(meter_provider)

    logger_provider = LoggerProvider(resource=resource)
    logger_provider.add_log_record_processor(
        BatchLogRecordProcessor(
            OTLPLogExporter(endpoint=_signal_endpoint("logs"), timeout=10),
            schedule_delay_millis=1000,
        )
    )

    if not getattr(logging, "_distribu_stock_otel_logging", False):
        LoggingInstrumentor().instrument(
            inject_trace_context=True,
            enable_log_auto_instrumentation=False,
        )
        logging._distribu_stock_otel_logging = True

    root = logging.getLogger()
    root.setLevel(settings.log_level.upper())
    for handler in list(root.handlers):
        root.removeHandler(handler)

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(JsonFormatter())
    root.addHandler(console_handler)
    root.addHandler(
        LoggingHandler(level=logging.DEBUG, logger_provider=logger_provider)
    )

    logging.getLogger("opentelemetry").setLevel(logging.WARNING)
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)

    _telemetry = Telemetry(tracer_provider, meter_provider, logger_provider)
    return _telemetry


def instrument_database(engine) -> None:
    """Genera spans de las consultas SQL para observar el flujo hasta la BD."""

    SQLAlchemyInstrumentor().instrument(engine=engine)


def shutdown_observability() -> None:
    """Exporta la telemetria pendiente antes de detener el proceso."""

    if _telemetry is None:
        return
    try:
        _telemetry.tracer_provider.force_flush(timeout_millis=5000)
        _telemetry.meter_provider.force_flush(timeout_millis=5000)
        _telemetry.logger_provider.force_flush(timeout_millis=5000)
    finally:
        _telemetry.tracer_provider.shutdown()
        _telemetry.meter_provider.shutdown()
        _telemetry.logger_provider.shutdown()
