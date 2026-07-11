# ContextWeaver

> Turn your documents into a smart knowledge base — ask questions, get answers with sources.

ContextWeaver is an AI-powered document intelligence platform. Upload any document — PDFs, images, audio files, or plain text — and it will automatically extract, organize, and index the content. Then ask natural language questions and get accurate answers with cited sources from your documents.

---

## What Can It Do?

| Feature | Description |
|---------|-------------|
| **Multi-format ingestion** | Upload PDFs, images (JPG/PNG), audio (MP3/WAV), or text files — all processed automatically |
| **Smart search** | Find relevant information using vector similarity, knowledge graph traversal, or both combined |
| **AI-powered answers** | Get concise, sourced answers from your documents using GPT-4 or any compatible LLM |
| **Knowledge graph** | Automatically extracts entities and relationships, building a connected graph of your data |
| **Multi-hop reasoning** | Answer complex questions that require connecting information from multiple parts of a document |
| **Built-in evaluation** | Measure answer quality with automated faithfulness, relevance, and recall scoring |

---

## How It Works

```
Upload Document → Extract Text → Split into Chunks → Generate Embeddings → Store
                                                                            ↓
Ask Question → Find Relevant Chunks → Generate Answer with Sources ← Search
```

1. **Upload** — Send a file through the API or web UI
2. **Process** — Text is extracted, chunked, and converted to vector embeddings
3. **Store** — Chunks go into a vector database; entities and relations go into a knowledge graph
4. **Query** — Ask a question; the system searches both databases and generates an answer
5. **Evaluate** — Optionally score answer quality for continuous improvement

---

## Quick Start

### Prerequisites

- Python 3.11+
- Docker & Docker Compose
- An OpenAI API key (or any OpenAI-compatible API)

### Step 1 — Clone the project

```bash
git clone https://github.com/Garvittt-API/Photon-v1.0.0.git
cd Photon-v1.0.0
```

### Step 2 — Start the databases

```bash
docker-compose up -d
```

This starts PostgreSQL, Neo4j, Redis, and MinIO in the background.

### Step 3 — Install dependencies

```bash
python -m venv .venv
.venv\Scripts\activate        # Windows
# source .venv/bin/activate   # macOS/Linux

pip install -e ".[dev]"
```

### Step 4 — Add your API key

```bash
cp .env.example .env
```

Open `.env` and set your key:

```
OPENAI_API_KEY=sk-your-key-here
```

### Step 5 — Run the app

```bash
python start.py
```

- **API**: http://localhost:8000
- **Web UI**: http://localhost:8501

### Step 6 — Verify

Open http://localhost:8000/health in your browser. You should see:

```json
{"status": "healthy", "version": "0.1.0"}
```

---

## Using the API

### Upload a document

```bash
curl -X POST http://localhost:8000/api/v1/ingest -F "file=@report.pdf"
```

### Ask a question

```bash
curl -X POST http://localhost:8000/api/v1/query \
  -H "Content-Type: application/json" \
  -d '{"question": "What are the main findings?"}'
```

### Advanced queries

```bash
# Multi-hop reasoning (for complex questions)
curl -X POST http://localhost:8000/api/v1/query/multihop \
  -H "Content-Type: application/json" \
  -d '{"question": "How do X and Y relate?"}'

# AI agent with tool-calling
curl -X POST http://localhost:8000/api/v1/query/agent \
  -H "Content-Type: application/json" \
  -d '{"question": "Summarize the key findings"}'
```

### Manage documents

```bash
# List all uploaded documents
curl http://localhost:8000/api/v1/documents

# Delete a document
curl -X DELETE http://localhost:8000/api/v1/documents/{document-id}
```

---

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/health` | Health check |
| GET | `/health/ready` | Readiness check (all services) |
| POST | `/api/v1/ingest` | Upload a document |
| POST | `/api/v1/query` | Ask a question (standard RAG) |
| POST | `/api/v1/query/multihop` | Multi-hop reasoning query |
| POST | `/api/v1/query/agent` | AI agent query |
| GET | `/api/v1/documents` | List all documents |
| GET | `/api/v1/documents/{id}` | Get document details |
| DELETE | `/api/v1/documents/{id}` | Delete a document |
| GET | `/api/v1/stats` | System statistics |
| GET | `/api/v1/metrics` | Request metrics |
| GET | `/api/v1/graph/stats` | Knowledge graph stats |
| POST | `/api/v1/eval/run` | Run evaluation |

---

## Supported File Types

| Category | Formats |
|----------|---------|
| Documents | PDF, TXT, MD, CSV, JSON |
| Images | JPG, JPEG, PNG, GIF, BMP |
| Audio | WAV, MP3, M4A, FLAC, OGG |

---

## Configuration

All settings are in `.env`. Key variables:

| Variable | Description | Default |
|----------|-------------|---------|
| `OPENAI_API_KEY` | Your API key (required) | — |
| `OPENAI_MODEL` | LLM model to use | `gpt-4o-mini` |
| `DATABASE_URL` | PostgreSQL connection | `postgresql+asyncpg://...` |
| `NEO4J_URI` | Neo4j connection | `bolt://localhost:7687` |
| `REDIS_URL` | Redis connection | `redis://localhost:6379` |

See `.env.example` for the full list.

---

## Development

```bash
# Run tests
pytest

# Lint code
ruff check .

# Format code
ruff format .

# Type check
mypy contextweaver
```

---

## Tech Stack

| Component | Technology |
|-----------|-----------|
| Backend | Python, FastAPI, Uvicorn |
| Frontend | Streamlit |
| Vector DB | PostgreSQL + pgvector |
| Graph DB | Neo4j |
| Cache | Redis |
| LLM | OpenAI / LangChain / LangGraph |
| Embeddings | BGE-M3 (local) |
| Reranker | BGE-reranker + LLM hybrid |

---

## License

MIT — see [LICENSE](LICENSE) for details.
