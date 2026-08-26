import logging
import sys

import structlog
from fastapi import FastAPI
from opentelemetry import trace
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.instrumentation.sqlalchemy import SQLAlchemyInstrumentor
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import (
    BatchSpanProcessor,
    ConsoleSpanExporter,
    SimpleSpanProcessor,
)
from prometheus_fastapi_instrumentator import Instrumentator
from sqlalchemy.engine import Engine
from sqlalchemy.ext.asyncio import AsyncEngine


def setup_logging():
    """Configure structlog for structured JSON logging"""
    logging.basicConfig(
        format="%(message)s",
        stream=sys.stdout,
        level=logging.INFO,
    )

    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.stdlib.add_log_level,
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.JSONRenderer(),
        ],
        logger_factory=structlog.stdlib.LoggerFactory(),
        cache_logger_on_first_use=True,
    )


def setup_tracing(app: FastAPI, engine: Engine | AsyncEngine | None = None):
    """Configure OpenTelemetry Tracing for FastAPI and SQLAlchemy"""
    provider = TracerProvider()
    if "pytest" in sys.modules:
        # Avoid background threads writing to closed sys.stdout during test teardowns
        provider.add_span_processor(SimpleSpanProcessor(ConsoleSpanExporter(out=sys.stdout)))
    else:
        # Normal application execution
        provider.add_span_processor(BatchSpanProcessor(ConsoleSpanExporter()))

    trace.set_tracer_provider(provider)

    FastAPIInstrumentor.instrument_app(app)
    if engine:
        SQLAlchemyInstrumentor().instrument(engine=engine.sync_engine)


def setup_metrics(app: FastAPI):
    """Expose Prometheus metrics endpoint at /metrics"""
    # Skip metric instrumentation during unit test execution
    if "pytest" in sys.modules:
        return

    Instrumentator(
        should_group_status_codes=False,
        excluded_handlers=["/metrics", "/docs", "/openapi.json", "/redoc"],
    ).instrument(app).expose(app, endpoint="/metrics")


logger = structlog.get_logger()
