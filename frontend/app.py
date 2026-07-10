import streamlit as st
import requests
from pathlib import Path

# ── Config ────────────────────────────────────────────────────────────
API_BASE = "http://localhost:8000/api/v1"
st.set_page_config(
    page_title="ContextWeaver",
    page_icon="🔮",
    layout="wide",
)

# ── Sidebar ───────────────────────────────────────────────────────────
with st.sidebar:
    st.title("🔮 ContextWeaver")
    st.markdown("Multi-modal document intelligence")

    tab = st.radio(
        "Navigation",
        ["Query", "Ingest", "Documents", "Eval", "Stats"],
        index=0,
    )

    st.divider()
    st.markdown("**Query Mode**")
    query_mode = st.selectbox(
        "Strategy",
        ["auto", "vector", "graph", "hybrid"],
        index=0,
    )

    use_reranker = st.checkbox("Use Reranker", value=True)
    max_results = st.slider("Max Results", 1, 10, 5)

# ── Query Tab ─────────────────────────────────────────────────────────
if tab == "Query":
    st.header("Query Documents")

    # Query type selector
    query_type = st.radio(
        "Query Type",
        ["Standard", "Multi-Hop", "Agent"],
        horizontal=True,
    )

    question = st.text_area(
        "Enter your question",
        placeholder="What is the main topic of the documents?",
        height=100,
    )

    if st.button("Search", type="primary"):
        if not question:
            st.warning("Please enter a question")
        else:
            with st.spinner("Searching..."):
                try:
                    if query_type == "Standard":
                        response = requests.post(
                            f"{API_BASE}/query",
                            json={
                                "question": question,
                                "strategy": query_mode,
                                "max_results": max_results,
                                "use_reranker": use_reranker,
                            },
                        )
                    elif query_type == "Multi-Hop":
                        response = requests.post(
                            f"{API_BASE}/query/multihop",
                            json={
                                "question": question,
                                "max_hops": 3,
                            },
                        )
                    else:
                        response = requests.post(
                            f"{API_BASE}/query/agent",
                            json={
                                "question": question,
                                "max_iterations": 5,
                            },
                        )

                    if response.status_code == 200:
                        result = response.json()

                        # Display answer
                        st.subheader("Answer")
                        st.markdown(result["answer"])

                        # Display sources
                        if result.get("sources"):
                            st.subheader("Sources")
                            for i, source in enumerate(result["sources"], 1):
                                with st.expander(f"Source {i}: {source.get('document', 'Unknown')}"):
                                    st.markdown(f"**Score:** {source.get('score', 0):.2f}")
                                    st.markdown(f"**Method:** {source.get('method', 'N/A')}")
                                    st.markdown(f"**Content:** {source.get('content', '')[:500]}")

                        # Display metadata
                        col1, col2, col3 = st.columns(3)
                        col1.metric("Latency", f"{result.get('latency_ms', 0)}ms")
                        col2.metric("Strategy", result.get("strategy_used", "auto"))
                        col3.metric("Confidence", f"{result.get('confidence', 0):.2f}")

                        # Multi-hop specific
                        if query_type == "Multi-Hop" and result.get("reasoning_chain"):
                            st.subheader("Reasoning Chain")
                            for i, step in enumerate(result["reasoning_chain"], 1):
                                st.markdown(f"**Step {i}:** {step}")

                    else:
                        st.error(f"Error: {response.text}")

                except requests.exceptions.ConnectionError:
                    st.error("Cannot connect to API. Is the server running?")

# ── Ingest Tab ────────────────────────────────────────────────────────
elif tab == "Ingest":
    st.header("Ingest Documents")

    uploaded_file = st.file_uploader(
        "Upload a document",
        type=["pdf", "txt", "md", "png", "jpg", "jpeg", "mp3", "wav"],
        help="Supported: PDF, Text, Images, Audio",
    )

    title = st.text_input("Document Title (optional)")

    if uploaded_file and st.button("Ingest", type="primary"):
        with st.spinner(f"Ingesting {uploaded_file.name}..."):
            try:
                files = {"file": (uploaded_file.name, uploaded_file.getvalue())}
                data = {}
                if title:
                    data["title"] = title

                response = requests.post(
                    f"{API_BASE}/ingest",
                    files=files,
                    data=data,
                )

                if response.status_code == 200:
                    result = response.json()
                    st.success(f"Ingested successfully!")
                    col1, col2, col3 = st.columns(3)
                    col1.metric("Chunks Created", result["chunks_created"])
                    col2.metric("Entities Found", result["entities_extracted"])
                    col3.metric("Document ID", result["document_id"][:8] + "...")
                else:
                    st.error(f"Error: {response.text}")

            except requests.exceptions.ConnectionError:
                st.error("Cannot connect to API. Is the server running?")

# ── Documents Tab ─────────────────────────────────────────────────────
elif tab == "Documents":
    st.header("Documents")

    if st.button("Refresh"):
        st.rerun()

    try:
        response = requests.get(f"{API_BASE}/documents")
        if response.status_code == 200:
            data = response.json()
            docs = data.get("documents", [])

            if not docs:
                st.info("No documents ingested yet.")
            else:
                for doc in docs:
                    with st.expander(f"📄 {doc['title']}"):
                        st.json(doc)

                        if st.button(f"Delete {doc['id'][:8]}...", key=f"del_{doc['id']}"):
                            del_response = requests.delete(f"{API_BASE}/documents/{doc['id']}")
                            if del_response.status_code == 200:
                                st.success("Deleted!")
                                st.rerun()
        else:
            st.error("Failed to fetch documents")

    except requests.exceptions.ConnectionError:
        st.error("Cannot connect to API. Is the server running?")

# ── Eval Tab ──────────────────────────────────────────────────────────
elif tab == "Eval":
    st.header("Evaluation")

    dataset = st.text_input("Dataset Path", "evals/datasets/sample.json")
    sample_size = st.number_input("Sample Size (0 = all)", 0, 1000, 0)

    if st.button("Run Evaluation", type="primary"):
        with st.spinner("Running evaluation..."):
            try:
                response = requests.post(
                    f"{API_BASE}/eval/run",
                    json={
                        "dataset_path": dataset,
                        "sample_size": sample_size if sample_size > 0 else None,
                    },
                )

                if response.status_code == 200:
                    result = response.json()

                    st.subheader("Results")
                    col1, col2, col3 = st.columns(3)
                    col1.metric("Faithfulness", f"{result['faithfulness']:.2f}")
                    col2.metric("Relevance", f"{result['relevance']:.2f}")
                    col3.metric("Context Recall", f"{result['context_recall']:.2f}")

                    col4, col5 = st.columns(2)
                    col4.metric("Pass Rate", f"{result['pass_rate']:.1%}")
                    col5.metric("Avg Latency", f"{result['avg_latency_ms']:.0f}ms")

                    st.metric("Test Cases", result["num_cases"])
                else:
                    st.error(f"Error: {response.text}")

            except requests.exceptions.ConnectionError:
                st.error("Cannot connect to API. Is the server running?")

# ── Stats Tab ─────────────────────────────────────────────────────────
elif tab == "Stats":
    st.header("System Statistics")

    try:
        # System stats
        response = requests.get(f"{API_BASE}/stats")
        if response.status_code == 200:
            stats = response.json()
            col1, col2, col3, col4 = st.columns(4)
            col1.metric("Documents", stats["total_documents"])
            col2.metric("Chunks", stats["total_chunks"])
            col3.metric("Queries", stats["total_queries"])
            col4.metric("Avg Latency", f"{stats['avg_latency_ms']:.0f}ms")

        # Graph stats
        response = requests.get(f"{API_BASE}/graph/stats")
        if response.status_code == 200:
            graph_stats = response.json()
            st.subheader("Knowledge Graph")

            col1, col2 = st.columns(2)
            col1.metric("Total Nodes", graph_stats["total_nodes"])
            col2.metric("Total Relationships", graph_stats["total_relationships"])

            if graph_stats.get("nodes"):
                st.markdown("**Node Types**")
                for node_type, count in graph_stats["nodes"].items():
                    st.markdown(f"- {node_type}: {count}")

            if graph_stats.get("relationships"):
                st.markdown("**Relationship Types**")
                for rel_type, count in graph_stats["relationships"].items():
                    st.markdown(f"- {rel_type}: {count}")

        # Health check
        response = requests.get(f"{API_BASE}/health/detailed")
        if response.status_code == 200:
            health = response.json()
            st.subheader("System Health")
            status = "🟢" if health["status"] == "healthy" else "🟡"
            st.markdown(f"**Status:** {status} {health['status'].title()}")

            for component, status in health.get("checks", {}).items():
                icon = "✅" if status == "ok" else "❌"
                st.markdown(f"- {icon} {component}: {status}")

    except requests.exceptions.ConnectionError:
        st.error("Cannot connect to API. Is the server running?")
