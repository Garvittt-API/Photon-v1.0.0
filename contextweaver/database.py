import json
import math
import asyncpg
from uuid import uuid4, UUID
from datetime import datetime

from contextweaver.config import settings


def _cosine_similarity(a: list[float], b: list[float]) -> float:
    """Compute cosine similarity between two vectors."""
    if len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(x * x for x in b))
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot / (norm_a * norm_b)


class Database:
    _pool: asyncpg.Pool | None = None

    async def _get_pool(self) -> asyncpg.Pool:
        if self._pool is None:
            self._pool = await asyncpg.create_pool(
                settings.database_url.replace("+asyncpg", ""),
                min_size=2,
                max_size=10,
            )
        return self._pool

    async def close(self):
        if self._pool:
            await self._pool.close()
            self._pool = None

    async def create_document(
        self,
        title: str,
        source: str,
        content_type: str,
        metadata: dict | None = None,
    ) -> UUID:
        pool = await self._get_pool()
        async with pool.acquire() as conn:
            row = await conn.fetchrow(
                """
                INSERT INTO documents (title, source, content_type, metadata)
                VALUES ($1, $2, $3, $4)
                RETURNING id
                """,
                title,
                source,
                content_type,
                json.dumps(metadata or {}),
            )
            return row["id"]

    async def create_chunk(
        self,
        document_id: UUID,
        chunk_index: int,
        content: str,
        content_type: str,
        embedding: list[float],
        metadata: dict | None = None,
    ) -> UUID:
        pool = await self._get_pool()
        async with pool.acquire() as conn:
            row = await conn.fetchrow(
                """
                INSERT INTO chunks (document_id, chunk_index, content, content_type, embedding, metadata)
                VALUES ($1, $2, $3, $4, $5::jsonb, $6)
                RETURNING id
                """,
                document_id,
                chunk_index,
                content,
                content_type,
                json.dumps(embedding),
                json.dumps(metadata or {}),
            )
            return row["id"]

    async def search_similar(
        self,
        query_embedding: list[float],
        limit: int = 5,
        score_threshold: float = 0.5,
    ) -> list[dict]:
        pool = await self._get_pool()
        async with pool.acquire() as conn:
            rows = await conn.fetch(
                """
                SELECT
                    c.id,
                    c.content,
                    c.content_type,
                    c.metadata,
                    c.embedding,
                    d.title AS document_title
                FROM chunks c
                JOIN documents d ON c.document_id = d.id
                """
            )

            results = []
            for row in rows:
                chunk_embedding = json.loads(row["embedding"]) if row["embedding"] else []
                if chunk_embedding:
                    score = _cosine_similarity(query_embedding, chunk_embedding)
                    if score > score_threshold:
                        results.append({
                            "id": row["id"],
                            "content": row["content"],
                            "content_type": row["content_type"],
                            "metadata": json.loads(row["metadata"]) if row["metadata"] else {},
                            "document_title": row["document_title"],
                            "similarity": score,
                        })

            results.sort(key=lambda x: x["similarity"], reverse=True)
            return results[:limit]

    async def log_query(
        self,
        question: str,
        answer: str,
        strategy: str,
        context_ids: list[UUID],
        latency_ms: int,
        metadata: dict | None = None,
    ) -> UUID:
        pool = await self._get_pool()
        async with pool.acquire() as conn:
            row = await conn.fetchrow(
                """
                INSERT INTO queries (question, answer, strategy, context_ids, latency_ms, metadata)
                VALUES ($1, $2, $3, $4, $5, $6)
                RETURNING id
                """,
                question,
                answer,
                strategy,
                [str(cid) for cid in context_ids],
                latency_ms,
                json.dumps(metadata or {}),
            )
            return row["id"]

    async def get_documents(self, skip: int = 0, limit: int = 50) -> list[dict]:
        pool = await self._get_pool()
        async with pool.acquire() as conn:
            rows = await conn.fetch(
                """
                SELECT id, title, source, content_type, metadata, created_at
                FROM documents
                ORDER BY created_at DESC
                OFFSET $1 LIMIT $2
                """,
                skip,
                limit,
            )
            return [dict(row) for row in rows]

    async def get_document(self, document_id: UUID) -> dict | None:
        pool = await self._get_pool()
        async with pool.acquire() as conn:
            row = await conn.fetchrow(
                """
                SELECT id, title, source, content_type, metadata, created_at
                FROM documents
                WHERE id = $1
                """,
                document_id,
            )
            return dict(row) if row else None

    async def delete_document(self, document_id: UUID) -> bool:
        pool = await self._get_pool()
        async with pool.acquire() as conn:
            result = await conn.execute(
                """
                DELETE FROM documents WHERE id = $1
                """,
                document_id,
            )
            return result.endswith("1")
