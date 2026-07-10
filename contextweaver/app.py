from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import structlog

from contextweaver.config import settings
from contextweaver.api.routes import router
from contextweaver.api.health import router as health_router
from contextweaver.api.eval_routes import router as eval_router

logger = structlog.get_logger()


@asynccontextmanager
async def lifespan(app: FastAPI):
    # ── Startup ────────────────────────────────────────────────────────
    logger.info("Starting ContextWeaver", env=settings.app_env)

    # Initialize PostgreSQL connection pool
    try:
        from contextweaver.database import Database
        db = Database()
        await db._get_pool()
        logger.info("PostgreSQL connected")
    except Exception as e:
        logger.warning("PostgreSQL unavailable", error=str(e))

    # Initialize Neo4j schema
    try:
        from contextweaver.graph.client import GraphClient
        from contextweaver.graph.schema import initialize_schema
        graph_client = GraphClient()
        await initialize_schema(graph_client)
        logger.info("Neo4j schema initialized")
    except Exception as e:
        logger.warning("Neo4j unavailable", error=str(e))

    yield

    # ── Shutdown ───────────────────────────────────────────────────────
    logger.info("Shutting down ContextWeaver")
    try:
        from contextweaver.database import Database
        db = Database()
        await db.close()
    except Exception:
        pass
    try:
        from contextweaver.graph.client import GraphClient
        client = GraphClient()
        await client.close()
    except Exception:
        pass


def create_app() -> FastAPI:
    app = FastAPI(
        title="ContextWeaver",
        description="Multi-modal document intelligence & knowledge graph platform",
        version="0.1.0",
        lifespan=lifespan,
    )

    # ── Middleware (order matters: last added = first executed) ──────────
    from contextweaver.monitoring import configure_logging
    from contextweaver.monitoring.middleware import MetricsMiddleware
    from contextweaver.monitoring.security import RateLimitMiddleware, SecurityHeadersMiddleware

    configure_logging(settings.app_log_level)

    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(RateLimitMiddleware)
    app.add_middleware(MetricsMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "DELETE"],
        allow_headers=["*"],
    )

    # ── Routes ─────────────────────────────────────────────────────────
    app.include_router(health_router, tags=["health"])
    app.include_router(router, prefix="/api/v1")
    app.include_router(eval_router, prefix="/api/v1")

    return app
