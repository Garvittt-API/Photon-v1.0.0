from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

router = APIRouter()


class EvalRunRequest(BaseModel):
    dataset_path: str = "evals/datasets/sample.json"
    sample_size: int | None = None


class EvalResult(BaseModel):
    num_cases: int
    faithfulness: float
    relevance: float
    context_recall: float
    avg_latency_ms: float
    pass_rate: float


class StatsResponse(BaseModel):
    total_documents: int
    total_chunks: int
    total_queries: int
    avg_latency_ms: float
    queries_today: int


class MetricsResponse(BaseModel):
    total_requests: int
    total_errors: int
    error_rate: float
    avg_latency_ms: float
    ingest_count: int
    uptime_seconds: float
    queries_by_strategy: dict[str, int]
    queries_by_status: dict[str, int]


@router.post("/eval/run", response_model=EvalResult)
async def run_eval(req: EvalRunRequest):
    from pathlib import Path
    from contextweaver.eval.harness import EvalHarness
    from contextweaver.retrieval.router import HybridRetriever
    from contextweaver.generation.generator import Generator

    harness = EvalHarness()
    retriever = HybridRetriever()
    gen = Generator()

    async def query_fn(question: str):
        contexts, strategy, _ = await retriever.retrieve(question, "auto", 5)
        result = await gen.generate(question, contexts)
        return {"answer": result.answer, "sources": result.sources}

    dataset_path = Path(req.dataset_path)
    if not dataset_path.exists():
        raise HTTPException(status_code=404, detail=f"Dataset not found: {req.dataset_path}")

    metrics = await harness.run_eval(
        dataset_path=dataset_path,
        query_fn=query_fn,
        sample_size=req.sample_size,
    )

    return EvalResult(
        num_cases=metrics.get("num_cases", 0),
        faithfulness=metrics.get("faithfulness", 0),
        relevance=metrics.get("relevance", 0),
        context_recall=metrics.get("context_recall", 0),
        avg_latency_ms=metrics.get("avg_latency_ms", 0),
        pass_rate=metrics.get("pass_rate", 0),
    )


@router.get("/stats", response_model=StatsResponse)
async def get_stats():
    from contextweaver.database import Database

    db = Database()
    docs = await db.get_documents(limit=1000)

    return StatsResponse(
        total_documents=len(docs),
        total_chunks=0,
        total_queries=0,
        avg_latency_ms=0,
        queries_today=0,
    )


@router.get("/graph/stats")
async def get_graph_stats():
    from contextweaver.graph.client import GraphClient

    client = GraphClient()

    try:
        session = await client.session()
        async with session:
            result = await session.run(
                """
                MATCH (n)
                WITH labels(n) AS label, count(n) AS count
                RETURN label, count
                ORDER BY count DESC
                """
            )
            nodes = {record["label"][0]: record["count"] async for record in result}

            result = await session.run(
                """
                MATCH ()-[r]->()
                WITH type(r) AS rel_type, count(r) AS count
                RETURN rel_type, count
                ORDER BY count DESC
                """
            )
            relationships = {record["rel_type"]: record["count"] async for record in result}

        return {
            "nodes": nodes,
            "relationships": relationships,
            "total_nodes": sum(nodes.values()),
            "total_relationships": sum(relationships.values()),
        }
    except Exception as e:
        return {
            "nodes": {},
            "relationships": {},
            "total_nodes": 0,
            "total_relationships": 0,
            "error": str(e),
        }


@router.get("/prompts")
async def list_prompts():
    return {
        "prompts": [
            {"name": "generation", "version": 1, "is_active": True, "description": "Main RAG generation prompt"},
            {"name": "extraction", "version": 1, "is_active": True, "description": "Entity extraction prompt"},
            {"name": "rerank", "version": 1, "is_active": True, "description": "LLM reranking prompt"},
        ]
    }


@router.get("/health/detailed")
async def detailed_health():
    import asyncio
    from contextweaver.config import settings

    async def check_postgres():
        try:
            import asyncpg
            conn = await asyncpg.connect(settings.database_url.replace("+asyncpg", ""))
            await conn.execute("SELECT 1")
            await conn.close()
            return "ok"
        except Exception as e:
            return f"error: {str(e)}"

    async def check_redis():
        try:
            import redis.asyncio as aioredis
            r = aioredis.from_url(settings.redis_url)
            await r.ping()
            await r.aclose()
            return "ok"
        except Exception as e:
            return f"error: {str(e)}"

    async def check_neo4j():
        try:
            from neo4j import AsyncGraphDatabase
            driver = AsyncGraphDatabase.driver(
                settings.neo4j_uri,
                auth=(settings.neo4j_user, settings.neo4j_password),
            )
            await driver.verify_connectivity()
            await driver.close()
            return "ok"
        except Exception as e:
            return f"error: {str(e)}"

    results = await asyncio.gather(
        check_postgres(),
        check_redis(),
        check_neo4j(),
    )

    checks = {"postgres": results[0], "redis": results[1], "neo4j": results[2]}

    return {
        "status": "healthy" if all(v == "ok" for v in checks.values()) else "degraded",
        "checks": checks,
    }


@router.get("/metrics", response_model=MetricsResponse)
async def get_metrics():
    from contextweaver.monitoring import metrics

    data = metrics.to_dict()
    return MetricsResponse(**data)
