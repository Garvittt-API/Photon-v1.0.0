from __future__ import annotations

import time
from uuid import UUID

from fastapi import APIRouter, UploadFile, File, HTTPException
from pydantic import BaseModel

router = APIRouter()


def _get_db():
    from contextweaver.database import Database
    return Database()


def _get_graph_ops():
    from contextweaver.graph.operations import GraphOperations
    return GraphOperations()


def _get_retriever():
    from contextweaver.retrieval.router import HybridRetriever
    return HybridRetriever()


def _get_generator():
    from contextweaver.generation.generator import Generator
    return Generator()


def _get_ingestion():
    from contextweaver.ingestion.router import IngestionRouter
    return IngestionRouter()


def _get_embedder():
    from contextweaver.processing.embedder import Embedder
    return Embedder()


def _get_extractor():
    from contextweaver.processing.extractor import EntityExtractor
    return EntityExtractor()


def _get_chunker():
    from contextweaver.processing.chunker import TextChunker
    return TextChunker()


# ── Models ────────────────────────────────────────────────────────────
class QueryRequest(BaseModel):
    question: str
    strategy: str = "auto"
    max_results: int = 5
    use_reranker: bool = True


class QueryResponse(BaseModel):
    answer: str
    sources: list[dict]
    strategy_used: str
    latency_ms: int
    confidence: float


class MultiHopRequest(BaseModel):
    question: str
    max_hops: int = 3


class MultiHopResponse(BaseModel):
    answer: str
    reasoning_chain: list[str]
    contexts: list[dict]
    confidence: float
    hops_used: int
    latency_ms: int


class AgentRequest(BaseModel):
    question: str
    max_iterations: int = 5


class AgentResponse(BaseModel):
    answer: str
    tool_calls: list[str]
    num_messages: int
    latency_ms: int


class IngestResponse(BaseModel):
    document_id: str
    chunks_created: int
    entities_extracted: int
    status: str


# ── Endpoints ─────────────────────────────────────────────────────────
@router.post("/query", response_model=QueryResponse)
async def query_documents(req: QueryRequest):
    start = time.time()
    retriever = _get_retriever()
    gen = _get_generator()
    db = _get_db()

    contexts, strategy_used, _ = await retriever.retrieve(
        query=req.question,
        strategy=req.strategy,
        max_results=req.max_results,
        use_reranker=req.use_reranker,
    )

    gen_result = await gen.generate(question=req.question, contexts=contexts)

    latency_ms = int((time.time() - start) * 1000)
    await db.log_query(
        question=req.question,
        answer=gen_result.answer,
        strategy=strategy_used,
        context_ids=[],
        latency_ms=latency_ms,
        metadata={"model": gen_result.model},
    )

    return QueryResponse(
        answer=gen_result.answer,
        sources=gen_result.sources,
        strategy_used=strategy_used,
        latency_ms=latency_ms,
        confidence=gen_result.confidence,
    )


@router.post("/query/multihop", response_model=MultiHopResponse)
async def query_multihop(req: MultiHopRequest):
    from contextweaver.generation.multihop import MultiHopGraph

    start = time.time()
    retriever = _get_retriever()

    multi_hop = MultiHopGraph(retriever=retriever)
    result = await multi_hop.query(question=req.question, max_hops=req.max_hops)

    latency_ms = int((time.time() - start) * 1000)
    return MultiHopResponse(
        answer=result["answer"],
        reasoning_chain=result["reasoning_chain"],
        contexts=result["contexts"],
        confidence=result["confidence"],
        hops_used=result["hops_used"],
        latency_ms=latency_ms,
    )


@router.post("/query/agent", response_model=AgentResponse)
async def query_agent(req: AgentRequest):
    from contextweaver.generation.agent import ToolCallingAgent

    start = time.time()
    retriever = _get_retriever()

    agent = ToolCallingAgent(retriever=retriever)
    result = await agent.query(question=req.question, max_iterations=req.max_iterations)

    latency_ms = int((time.time() - start) * 1000)
    return AgentResponse(
        answer=result["answer"],
        tool_calls=result["tool_calls"],
        num_messages=result["num_messages"],
        latency_ms=latency_ms,
    )


ALLOWED_EXTENSIONS = {".pdf", ".txt", ".md", ".png", ".jpg", ".jpeg", ".gif", ".webp",
                      ".mp3", ".wav", ".m4a", ".ogg", ".flac"}
MAX_FILE_SIZE = 50 * 1024 * 1024  # 50 MB


@router.post("/ingest", response_model=IngestResponse)
async def ingest_document(
    file: UploadFile = File(...),
    title: str | None = None,
):
    import tempfile
    from pathlib import Path

    # Validate file extension
    suffix = Path(file.filename or "unknown.txt").suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"File type '{suffix}' not supported. Allowed: {', '.join(sorted(ALLOWED_EXTENSIONS))}",
        )

    # Validate file size
    content = await file.read()
    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail=f"File too large. Maximum size is {MAX_FILE_SIZE // (1024 * 1024)} MB.",
        )

    ingestion = _get_ingestion()
    embedder = _get_embedder()
    chunker_mod = _get_chunker()
    extractor = _get_extractor()
    db = _get_db()
    graph_ops = _get_graph_ops()

    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        tmp.write(content)
        tmp_path = Path(tmp.name)

    try:
        result = await ingestion.ingest(tmp_path)

        doc_id = await db.create_document(
            title=title or file.filename or "Untitled",
            source=file.filename or "unknown",
            content_type=result.content.content_type.value,
            metadata=result.content.metadata,
        )

        await graph_ops.create_document(
            doc_id=str(doc_id),
            title=title or file.filename or "Untitled",
            metadata={"content_type": result.content.content_type.value},
        )

        chunks = chunker_mod.chunk(result.content.text)

        if chunks:
            texts = [c.content for c in chunks]
            embeddings = await embedder.embed(texts)

            for i, (chunk, embedding) in enumerate(zip(chunks, embeddings)):
                chunk_id = await db.create_chunk(
                    document_id=doc_id,
                    chunk_index=i,
                    content=chunk.content,
                    content_type=chunk.content_type,
                    embedding=embedding,
                    metadata=chunk.metadata,
                )
                await graph_ops.create_chunk(
                    chunk_id=str(chunk_id),
                    document_id=str(doc_id),
                    content=chunk.content,
                    chunk_index=i,
                    metadata=chunk.metadata,
                )

        entity_list, relation_list = await extractor.extract(result.content.text)
        for entity in entity_list:
            await graph_ops.create_entity(entity)
        for relation in relation_list:
            await graph_ops.create_relation(relation)

        return IngestResponse(
            document_id=str(doc_id),
            chunks_created=len(chunks),
            entities_extracted=len(entity_list),
            status="success",
        )
    finally:
        tmp_path.unlink(missing_ok=True)


@router.get("/documents")
async def list_documents(skip: int = 0, limit: int = 50):
    db = _get_db()
    docs = await db.get_documents(skip=skip, limit=limit)
    return {"documents": docs, "total": len(docs)}


@router.get("/documents/{document_id}")
async def get_document(document_id: str):
    try:
        doc_uuid = UUID(document_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid document ID")

    db = _get_db()
    graph_ops = _get_graph_ops()

    doc = await db.get_document(doc_uuid)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    graph_context = await graph_ops.get_entity_context(doc["title"])
    return {**doc, "graph": graph_context}


@router.delete("/documents/{document_id}")
async def delete_document(document_id: str):
    try:
        doc_uuid = UUID(document_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid document ID")

    db = _get_db()
    deleted = await db.delete_document(doc_uuid)
    if not deleted:
        raise HTTPException(status_code=404, detail="Document not found")

    return {"status": "deleted", "document_id": document_id}
