from __future__ import annotations

from contextweaver.config import settings


class Embedder:
    _instance = None
    _model = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    async def _get_model(self):
        if self._model is None:
            import asyncio
            from sentence_transformers import SentenceTransformer

            self._model = await asyncio.to_thread(
                SentenceTransformer,
                settings.embedding_model,
            )
        return self._model

    async def embed(self, texts: list[str]) -> list[list[float]]:
        model = await self._get_model()
        import asyncio

        embeddings = await asyncio.to_thread(
            model.encode,
            texts,
            normalize_embeddings=True,
            show_progress_bar=False,
        )
        return embeddings.tolist()

    async def embed_single(self, text: str) -> list[float]:
        result = await self.embed([text])
        return result[0]
