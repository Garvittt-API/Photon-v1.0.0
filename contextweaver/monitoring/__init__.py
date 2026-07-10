"""ContextWeaver monitoring — structured logging, request metrics, health tracking."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from collections import defaultdict

import structlog


def configure_logging(log_level: str = "info") -> None:
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.StackInfoRenderer(),
            structlog.dev.set_exc_info,
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.dev.ConsoleRenderer() if __debug__ else structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(
            getattr(__import__("logging"), log_level.upper(), 20)
        ),
        context_class=dict,
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=True,
    )


@dataclass
class Metrics:
    request_count: int = 0
    error_count: int = 0
    total_latency_ms: float = 0
    queries_by_strategy: dict[str, int] = field(default_factory=lambda: defaultdict(int))
    queries_by_status: dict[str, int] = field(default_factory=lambda: defaultdict(int))
    ingest_count: int = 0
    documents_count: int = 0
    _start_time: float = field(default_factory=time.time)

    def record_request(self, latency_ms: float, status: str = "success") -> None:
        self.request_count += 1
        self.total_latency_ms += latency_ms
        self.queries_by_status[status] += 1

    def record_query(self, strategy: str, latency_ms: float) -> None:
        self.queries_by_strategy[strategy] += 1
        self.record_request(latency_ms, "success")

    def record_error(self, latency_ms: float = 0) -> None:
        self.error_count += 1
        self.record_request(latency_ms, "error")

    def record_ingest(self) -> None:
        self.ingest_count += 1

    @property
    def avg_latency_ms(self) -> float:
        return self.total_latency_ms / self.request_count if self.request_count else 0

    @property
    def uptime_seconds(self) -> float:
        return time.time() - self._start_time

    def to_dict(self) -> dict:
        return {
            "total_requests": self.request_count,
            "total_errors": self.error_count,
            "error_rate": self.error_count / self.request_count if self.request_count else 0,
            "avg_latency_ms": round(self.avg_latency_ms, 1),
            "ingest_count": self.ingest_count,
            "uptime_seconds": round(self.uptime_seconds, 1),
            "queries_by_strategy": dict(self.queries_by_strategy),
            "queries_by_status": dict(self.queries_by_status),
        }


# Global metrics singleton
metrics = Metrics()
