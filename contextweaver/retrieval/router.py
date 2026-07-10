import time
from dataclasses import dataclass, field
from enum import Enum

from contextweaver.config import settings
from contextweaver.database import Database
from contextweaver.graph.operations import GraphOperations
from contextweaver.processing.embedder import Embedder


class RetrievalStrategy(str, Enum):
    VECTOR = "vector"
    GRAPH = "graph"
    HYBRID = "hybrid"
    AUTO = "auto"


@dataclass
class RetrievalResult:
    content: str
    source: str
    score: float
    metadata: dict = field(default_factory=dict)
    retrieval_method: str = "vector"


class RetrievalRouter:
    def __init__(self):
        self.db = Database()
        self.graph_ops = GraphOperations()
        self.embedder = Embedder()

    async def retrieve(
        self,
        query: str,
        strategy: RetrievalStrategy = RetrievalStrategy.AUTO,
        max_results: int = 5,
    ) -> list[RetrievalResult]:
        if strategy == RetrievalStrategy.AUTO:
            strategy = await self._determine_strategy(query)

        if strategy == RetrievalStrategy.VECTOR:
            return await self._vector_search(query, max_results)
        elif strategy == RetrievalStrategy.GRAPH:
            return await self._graph_search(query, max_results)
        else:
            return await self._hybrid_search(query, max_results)

    async def _determine_strategy(self, query: str) -> RetrievalStrategy:
        query_lower = query.lower()

        graph_keywords = [
            "who", "which", "relationship", "connected", "related",
            "author", "wrote", "created", "depends", "part of",
        ]

        if any(kw in query_lower for kw in graph_keywords):
            return RetrievalStrategy.GRAPH

        vector_keywords = [
            "what", "how", "explain", "describe", "summarize",
            "find", "search", "similar",
        ]

        if any(kw in query_lower for kw in vector_keywords):
            return RetrievalStrategy.VECTOR

        return RetrievalStrategy.HYBRID

    async def _vector_search(
        self, query: str, max_results: int
    ) -> list[RetrievalResult]:
        embedding = await self.embedder.embed_single(query)
        results = await self.db.search_similar(embedding, limit=max_results)

        return [
            RetrievalResult(
                content=r["content"],
                source=r.get("document_title", "Unknown"),
                score=float(r.get("similarity", 0)),
                metadata=r.get("metadata", {}),
                retrieval_method="vector",
            )
            for r in results
        ]

    async def _graph_search(
        self, query: str, max_results: int
    ) -> list[RetrievalResult]:
        entities = await self.graph_ops.search_entities(query, limit=3)

        results = []
        for entity in entities:
            context = await self.graph_ops.get_entity_context(entity["name"])
            if context:
                for chunk in context.get("chunks", []):
                    results.append(
                        RetrievalResult(
                            content=chunk,
                            source=f"Entity: {entity['name']}",
                            score=entity.get("score", 0.5),
                            metadata={
                                "entity": entity["name"],
                                "entity_type": entity.get("type"),
                            },
                            retrieval_method="graph",
                        )
                    )

        return results[:max_results]

    async def _hybrid_search(
        self, query: str, max_results: int
    ) -> list[RetrievalResult]:
        import asyncio

        vector_task = asyncio.create_task(
            self._vector_search(query, max_results)
        )
        graph_task = asyncio.create_task(
            self._graph_search(query, max_results)
        )

        vector_results, graph_results = await asyncio.gather(
            vector_task, graph_task
        )

        seen_contents = set()
        merged = []

        for v, g in zip(vector_results, graph_results):
            if v.content not in seen_contents:
                merged.append(v)
                seen_contents.add(v.content)
            if g.content not in seen_contents:
                merged.append(g)
                seen_contents.add(g.content)

        for r in vector_results + graph_results:
            if r.content not in seen_contents and len(merged) < max_results:
                merged.append(r)
                seen_contents.add(r.content)

        return merged[:max_results]


class HybridRetriever:
    def __init__(self):
        self.router = RetrievalRouter()
        self._reranker = None

    @property
    def reranker(self):
        if self._reranker is None:
            from contextweaver.retrieval.reranker import HybridReranker
            self._reranker = HybridReranker(use_cross_encoder=True, use_llm=False)
        return self._reranker

    async def retrieve(
        self,
        query: str,
        strategy: str = "auto",
        max_results: int = 5,
        use_reranker: bool = True,
    ) -> tuple[list[RetrievalResult], str, int]:
        start = time.time()

        strategy_enum = RetrievalStrategy(strategy) if strategy != "auto" else RetrievalStrategy.AUTO

        # Initial retrieval (get more candidates for reranking)
        fetch_count = max_results * 3 if use_reranker else max_results
        results = await self.router.retrieve(query, strategy_enum, fetch_count)

        # Rerank
        if use_reranker and results:
            results = await self.reranker.rerank(query, results, top_k=max_results)

        latency_ms = int((time.time() - start) * 1000)
        used_strategy = strategy_enum.value if strategy != "auto" else "auto"

        return results, used_strategy, latency_ms
