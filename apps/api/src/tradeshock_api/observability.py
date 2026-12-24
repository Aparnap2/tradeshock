"""Structured JSON logging with secret scrubbing and OpenTelemetry interface."""

from __future__ import annotations

import logging
import sys
from contextvars import ContextVar
from typing import Any

import structlog
from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import ConsoleSpanExporter, SimpleSpanProcessor

from tradeshock_contracts.config import AppSettings

correlation_id_var: ContextVar[str] = ContextVar("correlation_id", default="unassigned")
tenant_id_var: ContextVar[str | None] = ContextVar("tenant_id", default=None)

_SENSITIVE_KEY_FRAGMENTS = (
    "password",
    "passwd",
    "secret",
    "token",
    "authorization",
    "cookie",
    "api_key",
    "database_url",
)


def _scrub_secrets(
    _logger: Any,
    _method_name: str,
    event_dict: structlog.types.EventDict,
) -> structlog.types.EventDict:
    """Redact secret-like keys from structured log output."""
    for key in list(event_dict.keys()):
        lowered = key.lower()
        if any(fragment in lowered for fragment in _SENSITIVE_KEY_FRAGMENTS):
            event_dict[key] = "[REDACTED]"
    return event_dict


def _inject_context(
    _logger: Any,
    _method_name: str,
    event_dict: structlog.types.EventDict,
) -> structlog.types.EventDict:
    """Attach correlation_id and tenant_id from request ContextVars."""
    event_dict.setdefault("correlation_id", correlation_id_var.get())
    tenant_id = tenant_id_var.get()
    if tenant_id is not None:
        event_dict.setdefault("tenant_id", tenant_id)
    return event_dict


def configure_observability(settings: AppSettings) -> None:
    """Configure JSON structured logging and lightweight OpenTelemetry tracing."""
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.TimeStamper(fmt="iso", utc=True),
            structlog.stdlib.add_log_level,
            _inject_context,
            _scrub_secrets,
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.stdlib.BoundLogger,
        logger_factory=structlog.PrintLoggerFactory(file=sys.stdout),
        cache_logger_on_first_use=True,
    )
    logging.basicConfig(level=getattr(logging, settings.log_level, logging.INFO))

    current = trace.get_tracer_provider()
    if not isinstance(current, TracerProvider):
        resource = Resource.create({"service.name": settings.service_name})
        provider = TracerProvider(resource=resource)
        if settings.otel_console_export:
            provider.add_span_processor(SimpleSpanProcessor(ConsoleSpanExporter()))
        trace.set_tracer_provider(provider)


def get_logger(name: str) -> structlog.stdlib.BoundLogger:
    """Return a structured logger bound with ``service``."""
    return structlog.get_logger(name).bind(logger=name)  # type: ignore[no-any-return]


def get_tracer(name: str) -> trace.Tracer:
    """Return an OpenTelemetry tracer (no-op unless an exporter is configured)."""
    return trace.get_tracer(name)
