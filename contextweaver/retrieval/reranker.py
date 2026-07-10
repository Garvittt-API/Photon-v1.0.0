import asyncio
from dataclasses import dataclass

from contextweaver.config import settings
from contextweaver.retrieval.router import RetrievalResult


RERANK_PROMPT = """You are a relevance scorer. Rate how relevant each passage is to the query on a scale of 0.0 to 1.0.

Query: {query}

Passages to score:
{passages}

Return a JSON object with scores for each passage index (0-based):
{{"scores": [0.9, 0.3, 0.7, ...]}}"""


class CrossEncoderReranker:
    def __init__(self):
        self._model = None
        self._tokenizer = None

    async def _load_model(self):
        if self._model is None:
            from sentence_transformers import CrossEncoder

            self._model = await asyncio.to_thread(
                CrossEncoder,
                "BAAI/bge-reranker-v2-m3",
            )

    async def rerank(
        self,
        query: str,
        results: list[RetrievalResult],
        top_k: int = 5,
    ) -> list[RetrievalResult]:
        if not results:
            return []

        await self._load_model()

        pairs = [(query, r.content) for r in results]
        scores = await asyncio.to_thread(
            self._model.predict,
            pairs,
        )

        for result, score in zip(results, scores):
            result.score = float(score)

        results.sort(key=lambda x: x.score, reverse=True)
        return results[:top_k]


class LLMReranker:
    def __init__(self):
        pass

    async def rerank(
        self,
        query: str,
        results: list[RetrievalResult],
        top_k: int = 5,
    ) -> list[RetrievalResult]:
        from openai import AsyncOpenAI

        client = AsyncOpenAI(
            api_key=settings.openai_api_key,
            base_url=settings.openai_base_url,
        )

        passages_text = "\n\n".join(
            f"[{i}] {r.content[:300]}" for i, r in enumerate(results)
        )

        prompt = RERANK_PROMPT.format(query=query, passages=passages_text)

        response = await client.chat.completions.create(
            model=settings.llm_model,
            messages=[{"role": "user", "content": prompt}],
            response_format={"type": "json_object"},
            temperature=0.0,
        )

        import json

        data = json.loads(response.choices[0].message.content)
        scores = data.get("scores", [])

        for i, score in enumerate(scores):
            if i < len(results):
                results[i].score = float(score)

        results.sort(key=lambda x: x.score, reverse=True)
        return results[:top_k]


class HybridReranker:
    def __init__(self, use_cross_encoder: bool = True, use_llm: bool = True):
        self.cross_encoder = CrossEncoderReranker() if use_cross_encoder else None
        self.llm_reranker = LLMReranker() if use_llm else None

    async def rerank(
        self,
        query: str,
        results: list[RetrievalResult],
        top_k: int = 5,
    ) -> list[RetrievalResult]:
        if not results:
            return []

        rerankers = []
        if self.cross_encoder:
            rerankers.append(self.cross_encoder)
        if self.llm_reranker:
            rerankers.append(self.llm_reranker)

        if not rerankers:
            return results[:top_k]

        if len(rerankers) == 1:
            return await rerankers[0].rerank(query, results, top_k)

        # Run multiple rerankers and average scores
        tasks = [r.rerank(query, list(results), len(results)) for r in rerankers]
        all_results = await asyncio.gather(*tasks)

        # Average scores across rerankers
        score_map: dict[int, list[float]] = {i: [] for i in range(len(results))}

        for reranked in all_results:
            for i, r in enumerate(results):
                for j, rr in enumerate(reranked):
                    if rr.content == r.content:
                        score_map[i].append(rr.score)
                        break

        for i, r in enumerate(results):
            if score_map[i]:
                r.score = sum(score_map[i]) / len(score_map[i])

        results.sort(key=lambda x: x.score, reverse=True)
        return results[:top_k]
