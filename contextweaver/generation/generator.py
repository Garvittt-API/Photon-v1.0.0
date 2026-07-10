from dataclasses import dataclass

from contextweaver.config import settings
from contextweaver.retrieval.router import RetrievalResult


GENERATION_PROMPT = """You are ContextWeaver, a document intelligence assistant. Answer the user's question based on the provided context. If the context doesn't contain enough information, say so clearly.

Rules:
1. Always cite your sources using [Source: document_name] format
2. If multiple sources are relevant, synthesize them
3. Be precise and factual - don't hallucinate
4. If the answer is not in the context, say "I don't have enough information to answer this question based on the available documents."

Context:
{context}

Question: {question}

Answer:"""


@dataclass
class GenerationResult:
    answer: str
    sources: list[dict]
    confidence: float
    model: str


class Generator:
    def __init__(self):
        pass

    async def generate(
        self,
        question: str,
        contexts: list[RetrievalResult],
    ) -> GenerationResult:
        from openai import AsyncOpenAI

        client = AsyncOpenAI(
            api_key=settings.openai_api_key,
            base_url=settings.openai_base_url,
        )

        # Build context string with source attribution
        context_parts = []
        for i, ctx in enumerate(contexts, 1):
            context_parts.append(
                f"[Source {i}: {ctx.source}]\n{ctx.content}"
            )
        context_str = "\n\n".join(context_parts)

        prompt = GENERATION_PROMPT.format(
            context=context_str,
            question=question,
        )

        response = await client.chat.completions.create(
            model=settings.llm_model,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.1,
            max_tokens=2000,
        )

        answer = response.choices[0].message.content or ""

        # Extract sources from answer
        sources = [
            {
                "content": ctx.content[:200],
                "document": ctx.source,
                "score": ctx.score,
                "method": ctx.retrieval_method,
            }
            for ctx in contexts
        ]

        # Simple confidence based on source scores
        if contexts:
            avg_score = sum(ctx.score for ctx in contexts) / len(contexts)
            confidence = min(avg_score * 1.2, 1.0)
        else:
            confidence = 0.0

        return GenerationResult(
            answer=answer,
            sources=sources,
            confidence=confidence,
            model=settings.llm_model,
        )
