# ContextWeaver

Multi-modal document intelligence & knowledge graph platform.

## Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                        API Gateway / Auth                           │
├─────────────────────────────────────────────────────────────────────┤
│  ┌──────────────┐    ┌──────────────┐    ┌──────────────────────┐   │
│  │   Ingestion   │    │  Processing  │    │   Knowledge Layer    │   │
│  │    Router     │───▶│    Graph     │───▶│  pgvector + Neo4j    │   │
│  └──────────────┘    └──────────────┘    └──────────────────────┘   │
│  ┌──────────────────────────────────────────────────────────────┐   │
│  │              Retrieval Orchestrator (Hybrid)                  │   │
│  └──────────────────────────────────────────────────────────────┘   │
│  ┌──────────────────────────────────────────────────────────────┐   │
│  │         Generation + Eval Layer (RAGAS + LangSmith)          │   │
│  └──────────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────────┘
```

## Quick Start

### Prerequisites
- Docker & Docker Compose
- Python 3.11+

### 1. Start infrastructure
```bash
docker-compose up -d postgres neo4j redis minio
```

### 2. Install Python deps
```bash
python -m venv .venv
.venv\Scripts\activate  # Windows
pip install -e ".[dev]"
```

### 3. Run the API
```bash
uvicorn contextweaver.main:app --reload
```

### 4. Verify
```bash
curl http://localhost:8000/health
curl http://localhost:8000/health/ready
```

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/health` | Health check |
| GET | `/health/ready` | Readiness (checks all deps) |
| POST | `/api/v1/query` | Query knowledge base |
| POST | `/api/v1/ingest` | Ingest document |
| GET | `/api/v1/documents` | List documents |
| GET | `/api/v1/documents/{id}` | Get document |
| DELETE | `/api/v1/documents/{id}` | Delete document |

## Development

```bash
# Run tests
pytest

# Lint
ruff check .
ruff format .

# Type check
mypy contextweaver
```

## Tech Stack

- **API**: FastAPI + Uvicorn
- **Vector DB**: PostgreSQL + pgvector
- **Graph DB**: Neo4j
- **Cache**: Redis
- **Object Storage**: MinIO (S3-compatible)
- **LLM**: OpenAI / local models via LangChain
- **Embeddings**: BGE-M3
- **Eval**: RAGAS
- **Monitoring**: LangSmith + Prometheus
