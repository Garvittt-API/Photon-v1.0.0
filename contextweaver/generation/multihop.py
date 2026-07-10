from dataclasses import dataclass, field
from enum import Enum
from typing import Annotated, TypedDict

from langgraph.graph import StateGraph, END


class HopType(str, Enum):
    INITIAL = "initial"
    DECOMPOSE = "decompose"
    RETRIEVE = "retrieve"
    REASON = "reason"
    SYNTHESIZE = "synthesize"


@dataclass
class HopContext:
    query: str
    retrieved_docs: list[dict] = field(default_factory=list)
    reasoning_chain: list[str] = field(default_factory=list)
    sub_queries: list[str] = field(default_factory=list)
    confidence: float = 0.0


class MultiHopState(TypedDict):
    original_query: str
    current_query: str
    hop_count: int
    max_hops: int
    contexts: Annotated[list[dict], lambda x, y: x + y]
    reasoning: Annotated[list[str], lambda x, y: x + y]
    sub_queries: list[str]
    confidence: float
    done: bool


class QueryDecomposer:
    def __init__(self):
        pass

    async def decompose(self, query: str) -> list[str]:
        from openai import AsyncOpenAI
        from contextweaver.config import settings

        client = AsyncOpenAI(
            api_key=settings.openai_api_key,
            base_url=settings.openai_base_url,
        )

        prompt = f"""Decompose this complex question into 2-4 simpler sub-questions that can be answered independently.

Question: {query}

Return a JSON object with sub-questions:
{{"sub_questions": ["sub question 1", "sub question 2", ...]}}"""

        response = await client.chat.completions.create(
            model=settings.llm_model,
            messages=[{"role": "user", "content": prompt}],
            response_format={"type": "json_object"},
            temperature=0.0,
        )

        import json

        data = json.loads(response.choices[0].message.content)
        return data.get("sub_questions", [query])


class ReasoningEngine:
    def __init__(self):
        pass

    async def reason(
        self,
        query: str,
        contexts: list[dict],
        previous_reasoning: list[str],
    ) -> tuple[str, float]:
        from openai import AsyncOpenAI
        from contextweaver.config import settings

        client = AsyncOpenAI(
            api_key=settings.openai_api_key,
            base_url=settings.openai_base_url,
        )

        context_text = "\n\n".join(
            f"[Source {i+1}: {c.get('source', 'Unknown')}]\n{c.get('content', '')[:500]}"
            for i, c in enumerate(contexts[:5])
        )

        prev_reasoning_text = ""
        if previous_reasoning:
            prev_reasoning_text = "\n".join(
                f"- Step {i+1}: {r}" for i, r in enumerate(previous_reasoning)
            )

        prompt = f"""You are performing multi-hop reasoning to answer a complex question.

Original Question: {query}

Available Information:
{context_text}

Previous Reasoning Steps:
{prev_reasoning_text if prev_reasoning_text else "None yet"}

Based on the information above, provide your next reasoning step. Consider:
1. What new information have you found?
2. How does it relate to the original question?
3. Do you have enough information to answer, or do you need more?

Return a JSON object:
{{"reasoning": "your reasoning step", "confidence": 0.85, "needs_more": false}}"""

        response = await client.chat.completions.create(
            model=settings.llm_model,
            messages=[{"role": "user", "content": prompt}],
            response_format={"type": "json_object"},
            temperature=0.1,
        )

        import json

        data = json.loads(response.choices[0].message.content)
        return data.get("reasoning", ""), data.get("confidence", 0.5)


class MultiHopGraph:
    def __init__(self, retriever, reranker=None):
        self.retriever = retriever
        self.reranker = reranker
        self.decomposer = QueryDecomposer()
        self.reasoner = ReasoningEngine()
        self.graph = self._build_graph()

    def _build_graph(self) -> StateGraph:
        workflow = StateGraph(MultiHopState)

        # Add nodes
        workflow.add_node("decompose", self._decompose_node)
        workflow.add_node("retrieve", self._retrieve_node)
        workflow.add_node("reason", self._reason_node)
        workflow.add_node("synthesize", self._synthesize_node)

        # Add edges
        workflow.set_entry_point("decompose")
        workflow.add_edge("decompose", "retrieve")
        workflow.add_conditional_edges(
            "reason",
            self._should_continue,
            {
                "continue": "retrieve",
                "finish": "synthesize",
            },
        )
        workflow.add_edge("synthesize", END)

        return workflow.compile()

    async def _decompose_node(self, state: MultiHopState) -> dict:
        sub_queries = await self.decomposer.decompose(state["original_query"])
        return {
            "sub_queries": sub_queries,
            "current_query": sub_queries[0] if sub_queries else state["original_query"],
            "hop_count": 0,
        }

    async def _retrieve_node(self, state: MultiHopState) -> dict:
        query = state["current_query"]

        results, _, _ = await self.retriever.retrieve(
            query=query,
            strategy="hybrid",
            max_results=5,
        )

        if self.reranker:
            results = await self.reranker.rerank(query, results, top_k=3)

        contexts = [
            {
                "content": r.content,
                "source": r.source,
                "score": r.score,
                "method": r.retrieval_method,
            }
            for r in results
        ]

        return {
            "contexts": contexts,
            "hop_count": state["hop_count"] + 1,
        }

    async def _reason_node(self, state: MultiHopState) -> dict:
        reasoning, confidence = await self.reasoner.reason(
            query=state["original_query"],
            contexts=state["contexts"],
            previous_reasoning=state["reasoning"],
        )

        # Determine next query if we need more hops
        next_query = state["current_query"]
        if state["hop_count"] < state["max_hops"] and confidence < 0.8:
            remaining = [
                sq for sq in state["sub_queries"]
                if sq != state["current_query"]
            ]
            if remaining:
                next_query = remaining[0]

        return {
            "reasoning": [reasoning],
            "confidence": confidence,
            "current_query": next_query,
        }

    def _should_continue(self, state: MultiHopState) -> str:
        if state["hop_count"] >= state["max_hops"]:
            return "finish"
        if state["confidence"] >= 0.85:
            return "finish"
        if state["hop_count"] > 0 and not state.get("sub_queries"):
            return "finish"
        return "continue"

    async def _synthesize_node(self, state: MultiHopState) -> dict:
        from openai import AsyncOpenAI
        from contextweaver.config import settings

        client = AsyncOpenAI(
            api_key=settings.openai_api_key,
            base_url=settings.openai_base_url,
        )

        context_text = "\n\n".join(
            f"[{i+1}] {c['content'][:400]}" for i, c in enumerate(state["contexts"][:5])
        )

        reasoning_text = "\n".join(
            f"Step {i+1}: {r}" for i, r in enumerate(state["reasoning"])
        )

        prompt = f"""Synthesize a comprehensive answer from the multi-hop reasoning process.

Original Question: {state["original_query"]}

Reasoning Process:
{reasoning_text}

Evidence Gathered:
{context_text}

Provide a clear, well-structured answer that synthesizes all the information. Cite sources using [Source N] format."""

        response = await client.chat.completions.create(
            model=settings.llm_model,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.1,
            max_tokens=2000,
        )

        return {
            "done": True,
        }

    async def query(
        self,
        question: str,
        max_hops: int = 3,
    ) -> dict:
        initial_state: MultiHopState = {
            "original_query": question,
            "current_query": question,
            "hop_count": 0,
            "max_hops": max_hops,
            "contexts": [],
            "reasoning": [],
            "sub_queries": [],
            "confidence": 0.0,
            "done": False,
        }

        final_state = await self.graph.ainvoke(initial_state)

        return {
            "answer": final_state["reasoning"][-1] if final_state["reasoning"] else "",
            "contexts": final_state["contexts"],
            "reasoning_chain": final_state["reasoning"],
            "confidence": final_state["confidence"],
            "hops_used": final_state["hop_count"],
        }
