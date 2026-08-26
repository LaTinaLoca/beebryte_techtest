import time
import uuid

import structlog
from fastapi import Request
from opentelemetry import trace
from starlette.middleware.base import BaseHTTPMiddleware

logger = structlog.get_logger()


class ObservabilityMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        request_id = request.headers.get("X-Request-ID", str(uuid.uuid4()))
        start_time = time.time()

        # Inject OpenTelemetry trace context if active span exists
        span = trace.get_current_span()
        trace_id = hex(span.get_span_context().trace_id) if span.get_span_context().is_valid else "no-trace"

        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(
            request_id=request_id,
            trace_id=trace_id,
            path=request.url.path,
            method=request.method,
            client_ip=request.client.host if request.client else "unknown",
        )

        logger.info("request_started")

        try:
            response = await call_next(request)
            process_time = time.time() - start_time
            response.headers["X-Request-ID"] = request_id

            logger.info("request_completed", status_code=response.status_code, duration_ms=round(process_time * 1000, 2))
            return response
        except Exception as exc:
            process_time = time.time() - start_time
            logger.error("request_failed", error=str(exc), duration_ms=round(process_time * 1000, 2))
            raise exc
