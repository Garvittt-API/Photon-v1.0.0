import json
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class EvalCase:
    question: str
    expected_answer: str
    context: list[str] = field(default_factory=list)
    metadata: dict = field(default_factory=dict)


@dataclass
class EvalResult:
    case: EvalCase
    actual_answer: str
    faithfulness: float
    relevance: float
    context_recall: float
    latency_ms: int


class EvalHarness:
    def __init__(self):
        self.results: list[EvalResult] = []

    def load_dataset(self, path: Path) -> list[EvalCase]:
        with open(path) as f:
            data = json.load(f)

        return [
            EvalCase(
                question=item["question"],
                expected_answer=item["expected_answer"],
                context=item.get("context", []),
                metadata=item.get("metadata", {}),
            )
            for item in data
        ]

    async def run_eval(
        self,
        dataset_path: Path,
        query_fn,
        sample_size: int | None = None,
    ) -> dict:
        cases = self.load_dataset(dataset_path)
        if sample_size:
            cases = cases[:sample_size]

        results = []
        for case in cases:
            result = await self._eval_case(case, query_fn)
            results.append(result)

        self.results.extend(results)

        return self._compute_metrics(results)

    async def _eval_case(
        self,
        case: EvalCase,
        query_fn,
    ) -> EvalResult:
        import time

        start = time.time()
        response = await query_fn(case.question)
        latency_ms = int((time.time() - start) * 1000)

        # Compute metrics
        faithfulness = await self._compute_faithfulness(
            case.question, response["answer"], case.context
        )
        relevance = await self._compute_relevance(
            case.question, response["answer"], case.expected_answer
        )
        context_recall = await self._compute_context_recall(
            case.context, response.get("sources", [])
        )

        return EvalResult(
            case=case,
            actual_answer=response["answer"],
            faithfulness=faithfulness,
            relevance=relevance,
            context_recall=context_recall,
            latency_ms=latency_ms,
        )

    async def _compute_faithfulness(
        self, question: str, answer: str, context: list[str]
    ) -> float:
        from openai import AsyncOpenAI
        from contextweaver.config import settings

        client = AsyncOpenAI(
            api_key=settings.openai_api_key,
            base_url=settings.openai_base_url,
        )

        prompt = f"""Rate how faithful the answer is to the provided context on a scale of 0.0 to 1.0.
        
Context: {chr(10).join(context[:3])}
Question: {question}
Answer: {answer}

Rate 1.0 if the answer is fully supported by the context.
Rate 0.5 if the answer is partially supported.
Rate 0.0 if the answer contradicts or is unrelated to the context.

Return only the numeric score."""

        response = await client.chat.completions.create(
            model=settings.llm_model,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.0,
            max_tokens=10,
        )

        try:
            return float(response.choices[0].message.content.strip())
        except (ValueError, TypeError):
            return 0.5

    async def _compute_relevance(
        self, question: str, answer: str, expected: str
    ) -> float:
        from openai import AsyncOpenAI
        from contextweaver.config import settings

        client = AsyncOpenAI(
            api_key=settings.openai_api_key,
            base_url=settings.openai_base_url,
        )

        prompt = f"""Rate how relevant and similar the answer is to the expected answer on a scale of 0.0 to 1.0.

Question: {question}
Expected: {expected}
Actual: {answer}

Rate 1.0 if they convey the same information.
Rate 0.5 if they are partially similar.
Rate 0.0 if they are completely different.

Return only the numeric score."""

        response = await client.chat.completions.create(
            model=settings.llm_model,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.0,
            max_tokens=10,
        )

        try:
            return float(response.choices[0].message.content.strip())
        except (ValueError, TypeError):
            return 0.5

    async def _compute_context_recall(
        self, expected_context: list[str], retrieved_sources: list[dict]
    ) -> float:
        if not expected_context:
            return 1.0

        retrieved_contents = [s.get("content", "") for s in retrieved_sources]

        overlap = 0
        for exp in expected_context:
            for ret in retrieved_contents:
                if exp[:50] in ret or ret[:50] in exp:
                    overlap += 1
                    break

        return overlap / len(expected_context) if expected_context else 0.0

    def _compute_metrics(self, results: list[EvalResult]) -> dict:
        if not results:
            return {}

        avg_faithfulness = sum(r.faithfulness for r in results) / len(results)
        avg_relevance = sum(r.relevance for r in results) / len(results)
        avg_recall = sum(r.context_recall for r in results) / len(results)
        avg_latency = sum(r.latency_ms for r in results) / len(results)

        return {
            "num_cases": len(results),
            "faithfulness": round(avg_faithfulness, 3),
            "relevance": round(avg_relevance, 3),
            "context_recall": round(avg_recall, 3),
            "avg_latency_ms": round(avg_latency, 0),
            "pass_rate": round(
                sum(
                    1
                    for r in results
                    if r.faithfulness >= 0.7 and r.relevance >= 0.7
                )
                / len(results),
                3,
            ),
        }
