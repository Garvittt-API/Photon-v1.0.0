"""FastAPI middleware for request metrics and logging."""

from __future__ import annotations

import time
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response
import structlog

from contextweaver.monitoring import metrics

logger = structlog.get_logger()


class MetricsMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        start = time.time()
        path = request.url.path
        method = request.method

        # Skip metrics for health checks and static
        if path.startswith("/health") or path.startswith("/docs") or path.startswith("/openapi"):
            return await call_next(request)

        response = None
        status = "success"
        try:
            response = await call_next(request)
            if response.status_code >= 400:
                status = "error"
        except Exception:
            status = "error"
            raise
        finally:
            latency_ms = (time.time() - start) * 1000
            metrics.record_request(latency_ms, status)
            logger.info(
                "request",
                method=method,
                path=path,
                status_code=response.status_code if response else 500,
                latency_ms=round(latency_ms, 1),
            )

        return response
