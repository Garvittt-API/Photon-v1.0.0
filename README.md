# ContextWeaver (Photon v1.0.0)

**A multi-modal document intelligence & RAG (Retrieval-Augmented Generation) platform.**

Upload documents (PDFs, images, audio, text) → ContextWeaver chunks them, generates embeddings, builds a knowledge graph, and lets you ask natural-language questions with sourced, attributed answers.

---

## What It Does

```
Your Documents ──▶ Ingestion ──▶ Processing ──▶ Storage ──▶ Retrieval ──▶ Answer
 (PDF/image/audio)   (extract)    (chunk/embed)   (pgvector    (search)     (LLM
                                    /NER)        + Neo4j)                  + sources)
```

1. **Ingest** — Upload any format. PDFs are parsed with PyMuPDF, images captioned via OpenAI Vision, audio transcribed with Whisper.
2. **Process** — Text is split into overlapping chunks, converted to 1024-dim embeddings (BGE-M3), and entities/relations extracted via LLM.
3. **Store** — Chunks go into PostgreSQL (pgvector) for similarity search. Entities and relations go into Neo4j as a knowledge graph.
4. **Retrieve** — Three strategies: vector search, graph traversal, or hybrid (both combined with cross-encoder reranking).
5. **Generate** — LLM produces answers with source citations. Supports standard RAG, tool-calling agent, or multi-hop reasoning.
6. **Evaluate** — Built-in LLM-as-judge evaluation (faithfulness, relevance, context recall).

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                     Streamlit Frontend (:8501)                   │
├─────────────────────────────────────────────────────────────────┤
│                      FastAPI Backend (:8000)                     │
├────────────┬────────────┬─────────────┬────────────┬────────────┤
│ Ingestion  │ Processing │  Retrieval  │ Generation │    Eval    │
│  Router    │  Chunker   │   Hybrid    │  Standard  │  LLM-as-  │
│  PDF/Image │  Embedder  │   Vector    │  Agent     │  Judge     │
│  Audio     │  Extractor │   Graph     │  MultiHop  │            │
├────────────┴────────────┴─────────────┴────────────┴────────────┤
│         PostgreSQL (pgvector)  │  Neo4j  │  Redis  │  MinIO     │
└─────────────────────────────────────────────────────────────────┘
```

---

## Prerequisites

- **Docker & Docker Compose** — for infrastructure services
- **Python 3.11+** — for the application
- **OpenAI API key** — for LLM calls and image captioning (or any OpenAI-compatible API)

---

## Quick Start

### 1. Clone and enter the project

```bash
git clone https://github.com/Garvittt-API/Photon-v1.0.0.git
cd Photon-v1.0.0
```

### 2. Start infrastructure services

```bash
docker-compose up -d postgres neo4j redis minio
```

This starts:
| Service | Port | Purpose |
|---------|------|---------|
| PostgreSQL + pgvector | 5432 | Vector search & document storage |
| Neo4j | 7687 | Knowledge graph |
| Redis | 6379 | Caching |
| MinIO | 9000 | File/object storage |

### 3. Set up Python environment

```bash
python -m venv .venv

# Windows
.venv\Scripts\activate

# macOS/Linux
source .venv/bin/activate

pip install -e ".[dev]"
```

### 4. Configure environment

Copy the example and fill in your API key:

```bash
cp .env.example .env
```

Edit `.env` — at minimum, set:

```
OPENAI_API_KEY=sk-your-actual-key-here
```

### 5. Start the application

```bash
# Option A: Start both API + Frontend
python start.py

# Option B: Start individually
uvicorn contextweaver.main:app --reload        # API on :8000
streamlit run frontend/app.py                   # Frontend on :8501

# Option C: Windows double-click
start.bat
```

### 6. Verify it's running

```bash
curl http://localhost:8000/health
# → {"status": "healthy", "version": "0.1.0", "environment": "development"}
```

Open **http://localhost:8501** for the web UI.

---

## Usage

### Upload a document

```bash
curl -X POST http://localhost:8000/api/v1/ingest \
  -F "file=@your_document.pdf"
```

Supported formats: PDF, PNG, JPG, JPEG, GIF, BMP, WAV, MP3, M4A, FLAC, OGG, TXT, MD, CSV, JSON

### Ask a question

```bash
# Standard RAG query
curl -X POST http://localhost:8000/api/v1/query \
  -H "Content-Type: application/json" \
  -d '{"question": "What is the main topic of the document?", "strategy": "hybrid"}'

# Multi-hop reasoning (for complex questions)
curl -X POST http://localhost:8000/api/v1/query/multihop \
  -H "Content-Type: application/json" \
  -d '{"question": "How do X and Y relate to each other?"}'

# Tool-calling agent
curl -X POST http://localhost:8000/api/v1/query/agent \
  -H "Content-Type: application/json" \
  -d '{"question": "Summarize the key findings"}'
```

### Query strategies

| Strategy | Best for |
|----------|----------|
| `auto` | Let the system decide (default) |
| `vector` | Semantic similarity search |
| `graph` | Relationship-based queries |
| `hybrid` | Combines both, best accuracy |

### List and manage documents

```bash
# List all documents
curl http://localhost:8000/api/v1/documents

# Get a specific document
curl http://localhost:8000/api/v1/documents/{document-id}

# Delete a document
curl -X DELETE http://localhost:8000/api/v1/documents/{document-id}
```

### Run evaluations

```bash
curl -X POST http://localhost:8000/api/v1/eval/run \
  -H "Content-Type: application/json" \
  -d '{"dataset_path": "evals/datasets/sample.json"}'
```

---

## API Reference

### Health

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/health` | Simple health check |
| GET | `/health/ready` | Readiness (checks Postgres, Redis, Neo4j) |
| GET | `/health/detailed` | Parallel dependency checks with details |

### Documents

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/ingest` | Upload and ingest a document |
| GET | `/api/v1/documents` | List all documents (paginated) |
| GET | `/api/v1/documents/{id}` | Get document with graph context |
| DELETE | `/api/v1/documents/{id}` | Delete a document |

### Queries

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/query` | Standard RAG query |
| POST | `/api/v1/query/multihop` | Multi-hop reasoning query |
| POST | `/api/v1/query/agent` | Tool-calling agent query |

### Monitoring & Eval

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/v1/stats` | Document and query statistics |
| GET | `/api/v1/metrics` | Request metrics (counts, latency, errors) |
| GET | `/api/v1/graph/stats` | Knowledge graph node/relationship counts |
| GET | `/api/v1/prompts` | List prompt versions |
| POST | `/api/v1/eval/run` | Run evaluation against a dataset |

---

## Configuration

All settings are managed via environment variables (see `.env.example`):

| Variable | Default | Description |
|----------|---------|-------------|
| `APP_ENV` | `development` | Environment name |
| `DATABASE_URL` | `postgresql+asyncpg://...` | PostgreSQL connection string |
| `NEO4J_URI` | `bolt://localhost:7687` | Neo4j connection URI |
| `NEO4J_USER` | `neo4j` | Neo4j username |
| `NEO4J_PASSWORD` | `password` | Neo4j password |
| `REDIS_URL` | `redis://localhost:6379` | Redis connection string |
| `MINIO_ENDPOINT` | `localhost:9000` | MinIO endpoint |
| `OPENAI_API_KEY` | — | OpenAI API key (required) |
| `OPENAI_BASE_URL` | `https://api.openai.com/v1` | Override for local/custom LLMs |
| `OPENAI_MODEL` | `gpt-4o-mini` | Model for generation |
| `EMBEDDING_MODEL` | `BAAI/bge-m3` | Embedding model (local) |
| `RERANKER_MODEL` | `BAAI/bge-reranker-v2-m3` | Reranker model (local) |
| `CORS_ORIGINS` | `["*"]` | Allowed CORS origins |

---

## Development

### Run tests

```bash
pytest                    # Run all tests
pytest -v                 # Verbose output
pytest tests/test_core.py # Unit tests only
```

### Lint and format

```bash
ruff check .              # Check for issues
ruff format .             # Auto-format
```

### Type checking

```bash
mypy contextweaver        # Strict type analysis
```

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Language | Python 3.11+ |
| API Framework | FastAPI + Uvicorn |
| Frontend | Streamlit |
| Vector Database | PostgreSQL + pgvector |
| Graph Database | Neo4j 5 |
| Cache | Redis 7 |
| Object Storage | MinIO (S3-compatible) |
| LLM Framework | LangChain + LangGraph |
| LLM Provider | OpenAI API (configurable) |
| Embeddings | sentence-transformers (BGE-M3, 1024-dim) |
| Reranker | CrossEncoder (BGE-reranker-v2-m3) + LLM hybrid |
| PDF Processing | PyMuPDF |
| Image Processing | Pillow + OpenAI Vision API |
| Audio Processing | OpenAI Whisper (large-v3) |
| Logging | structlog |
| Testing | pytest + pytest-asyncio + httpx |
| Linting | ruff |
| Type Checking | mypy (strict) |
| Packaging | hatchling |
| Containerization | Docker + Docker Compose |

---

## Project Structure

```
Photon-v1.0.0/
├── contextweaver/           # Main application package
│   ├── main.py              # FastAPI entry point
│   ├── app.py               # App factory, lifespan, middleware
│   ├── config.py            # Pydantic Settings (all env vars)
│   ├── database.py          # PostgreSQL async database layer
│   ├── api/                 # HTTP API routes
│   ├── ingestion/           # Multi-modal document ingestion
│   ├── processing/          # Chunking, embedding, NER/RE
│   ├── retrieval/           # Hybrid retrieval + reranking
│   ├── generation/          # RAG, agent, multi-hop reasoning
│   ├── graph/               # Neo4j knowledge graph operations
│   ├── eval/                # LLM-as-judge evaluation
│   └── monitoring/          # Logging, metrics, security
├── frontend/                # Streamlit web UI
├── scripts/                 # DB setup utilities
├── tests/                   # Test suite
├── evals/                   # Evaluation datasets
├── docker-compose.yml       # Infrastructure services
├── Dockerfile               # API container build
├── pyproject.toml           # Project config & dependencies
├── start.py                 # Cross-platform launcher
└── start.bat                # Windows launcher
```

---

## License

MIT
