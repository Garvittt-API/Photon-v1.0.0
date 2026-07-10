from typing import Annotated, TypedDict, Sequence
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage
from langchain_core.tools import tool
from langgraph.graph import StateGraph, END
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode

from contextweaver.config import settings


class AgentState(TypedDict):
    messages: Annotated[Sequence[BaseMessage], add_messages]


class ToolCallingAgent:
    def __init__(self, retriever, reranker=None):
        self.retriever = retriever
        self.reranker = reranker
        self.tools = self._create_tools()
        self.graph = self._build_graph()

    def _create_tools(self):
        @tool
        async def search_documents(query: str) -> str:
            """Search the document knowledge base for relevant information."""
            results, strategy, latency = await self.retriever.retrieve(
                query=query,
                strategy="hybrid",
                max_results=5,
            )

            if self.reranker:
                results = await self.reranker.rerank(query, results, top_k=3)

            if not results:
                return "No relevant documents found."

            formatted = []
            for i, r in enumerate(results, 1):
                formatted.append(
                    f"[{i}] (Score: {r.score:.2f}, Source: {r.source})\n{r.content[:300]}"
                )

            return "\n\n".join(formatted)

        @tool
        async def get_entity_info(entity_name: str) -> str:
            """Get information about a specific entity from the knowledge graph."""
            from contextweaver.graph.operations import GraphOperations

            graph_ops = GraphOperations()
            context = await graph_ops.get_entity_context(entity_name)

            if not context:
                return f"No information found for entity: {entity_name}"

            entity = context.get("entity", {})
            chunks = context.get("chunks", [])
            relations = context.get("relations", [])

            parts = [f"Entity: {entity.get('name', 'Unknown')} ({entity.get('type', 'Unknown')})"]

            if chunks:
                parts.append("Referenced in:")
                for chunk in chunks[:3]:
                    parts.append(f"  - {chunk[:200]}")

            if relations:
                parts.append("Related to:")
                for rel in relations[:5]:
                    parts.append(f"  - {rel['name']} ({rel['relation']})")

            return "\n".join(parts)

        @tool
        async def search_entities(query: str) -> str:
            """Search for entities in the knowledge graph."""
            from contextweaver.graph.operations import GraphOperations

            graph_ops = GraphOperations()
            entities = await graph_ops.search_entities(query, limit=5)

            if not entities:
                return "No entities found."

            formatted = []
            for e in entities:
                formatted.append(
                    f"- {e['name']} ({e['type']}): {e.get('description', 'No description')}"
                )

            return "\n".join(formatted)

        return [search_documents, get_entity_info, search_entities]

    def _build_graph(self) -> StateGraph:
        from langchain_openai import ChatOpenAI

        llm = ChatOpenAI(
            model=settings.llm_model,
            api_key=settings.openai_api_key,
            base_url=settings.openai_base_url,
            temperature=0.1,
        )
        llm_with_tools = llm.bind_tools(self.tools)

        def agent_node(state: AgentState):
            response = llm_with_tools.invoke(state["messages"])
            return {"messages": [response]}

        tool_node = ToolNode(self.tools)

        def should_continue(state: AgentState):
            last_message = state["messages"][-1]
            if hasattr(last_message, "tool_calls") and last_message.tool_calls:
                return "tools"
            return END

        workflow = StateGraph(AgentState)

        workflow.add_node("agent", agent_node)
        workflow.add_node("tools", tool_node)

        workflow.set_entry_point("agent")
        workflow.add_conditional_edges("agent", should_continue, {"tools": "tools", END: END})
        workflow.add_edge("tools", "agent")

        return workflow.compile()

    async def query(
        self,
        question: str,
        max_iterations: int = 5,
    ) -> dict:
        from langchain_core.messages import HumanMessage

        initial_state: AgentState = {
            "messages": [HumanMessage(content=question)],
        }

        result = await self.graph.ainvoke(
            initial_state,
            {"recursion_limit": max_iterations},
        )

        messages = result["messages"]
        answer = ""
        tool_calls = []

        for msg in reversed(messages):
            if isinstance(msg, AIMessage) and msg.content:
                answer = msg.content
                break

        for msg in messages:
            if hasattr(msg, "tool_calls"):
                for tc in msg.tool_calls:
                    tool_calls.append(tc["name"])

        return {
            "answer": answer,
            "tool_calls": tool_calls,
            "num_messages": len(messages),
        }
