import pytest
import json
import tempfile
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

from contextweaver.processing.chunker import TextChunker, Chunk


class TestTextChunker:
    def setup_method(self):
        self.chunker = TextChunker(chunk_size=50, overlap=10, min_chunk_size=10)

    def test_empty_text(self):
        chunks = self.chunker.chunk("")
        assert chunks == []

    def test_short_text_below_min(self):
        chunks = self.chunker.chunk("hi")
        assert chunks == []

    def test_single_chunk(self):
        text = "This is a test paragraph that is long enough to create a chunk."
        chunks = self.chunker.chunk(text)
        assert len(chunks) >= 1
        assert all(isinstance(c, Chunk) for c in chunks)
        assert chunks[0].content_type == "text"

    def test_multiple_chunks(self):
        paragraphs = [f"Paragraph {i} with enough words to exceed the threshold for chunking." for i in range(10)]
        text = "\n\n".join(paragraphs)
        chunks = self.chunker.chunk(text)
        assert len(chunks) > 1

    def test_chunk_metadata(self):
        text = "This is a test paragraph that is long enough to create a chunk with metadata."
        chunks = self.chunker.chunk(text, content_type="audio_transcript", metadata={"source": "test"})
        assert chunks[0].content_type == "audio_transcript"
        assert chunks[0].metadata == {"source": "test"}

    def test_chunk_indices_sequential(self):
        paragraphs = [f"Paragraph {i} with enough words to exceed the threshold for chunking." for i in range(5)]
        text = "\n\n".join(paragraphs)
        chunks = self.chunker.chunk(text)
        for i, chunk in enumerate(chunks):
            assert chunk.index == i


class TestBaseIngestion:
    def test_detect_content_type_pdf(self):
        from contextweaver.ingestion.base import detect_content_type, ContentType
        assert detect_content_type(Path("test.pdf")) == ContentType.PDF

    def test_detect_content_type_image(self):
        from contextweaver.ingestion.base import detect_content_type, ContentType
        for ext in [".png", ".jpg", ".jpeg", ".gif", ".webp"]:
            assert detect_content_type(Path(f"test{ext}")) == ContentType.IMAGE

    def test_detect_content_type_audio(self):
        from contextweaver.ingestion.base import detect_content_type, ContentType
        for ext in [".mp3", ".wav", ".m4a", ".ogg", ".flac"]:
            assert detect_content_type(Path(f"test{ext}")) == ContentType.AUDIO

    def test_detect_content_type_text(self):
        from contextweaver.ingestion.base import detect_content_type, ContentType
        for ext in [".txt", ".md"]:
            assert detect_content_type(Path(f"test{ext}")) == ContentType.TEXT

    def test_detect_content_type_unknown(self):
        from contextweaver.ingestion.base import detect_content_type, ContentType
        assert detect_content_type(Path("test.xyz")) == ContentType.TEXT


class TestPDFIngestion:
    def test_can_handle(self):
        from contextweaver.ingestion.pdf import PDFIngestion
        ingestion = PDFIngestion()
        assert ingestion.can_handle(Path("test.pdf"))
        assert not ingestion.can_handle(Path("test.txt"))

    @pytest.mark.asyncio
    async def test_extract_with_mock_pdf(self):
        from contextweaver.ingestion.pdf import PDFIngestion

        mock_doc = MagicMock()
        mock_doc.__len__ = MagicMock(return_value=1)
        mock_doc.metadata = {"title": "Test", "author": "Author"}
        mock_page = MagicMock()
        mock_page.get_text.return_value = "Test content from PDF"
        mock_page.find_tables.return_value = []
        mock_page.get_images.return_value = []
        mock_doc.__getitem__ = MagicMock(return_value=mock_page)

        with patch("fitz.open", return_value=mock_doc):
            ingestion = PDFIngestion()
            result = await ingestion.extract(Path("test.pdf"))
            assert result.text == "Test content from PDF"
            assert result.metadata["page_count"] == 1


class TestEntityExtractor:
    @pytest.mark.asyncio
    async def test_extract_mock(self):
        from contextweaver.processing.extractor import EntityExtractor

        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = json.dumps({
            "entities": [
                {"name": "Python", "type": "CONCEPT", "description": "Programming language"}
            ],
            "relations": [
                {"source": "Python", "target": "Programming", "relation_type": "PART_OF", "description": ""}
            ]
        })

        mock_client = AsyncMock()
        mock_client.chat.completions.create = AsyncMock(return_value=mock_response)

        with patch("openai.AsyncOpenAI", return_value=mock_client):
            extractor = EntityExtractor()
            entities, relations = await extractor.extract("Python is a programming language.")
            assert len(entities) == 1
            assert entities[0].name == "Python"
            assert len(relations) == 1
            assert relations[0].relation_type == "PART_OF"


class TestIngestionRouter:
    @pytest.mark.asyncio
    async def test_ingest_text_file(self):
        from contextweaver.ingestion.router import IngestionRouter

        with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False) as f:
            f.write("This is a test document with enough content to be chunked properly. " * 10)
            tmp_path = Path(f.name)

        try:
            router = IngestionRouter()
            result = await router.ingest(tmp_path)
            assert result.content.content_type.value == "text"
            assert len(result.content.text) > 0
        finally:
            tmp_path.unlink()


class TestRetrievalRouter:
    def test_determine_strategy_vector(self):
        from contextweaver.retrieval.router import RetrievalRouter, RetrievalStrategy
        router = RetrievalRouter()
        import asyncio
        strategy = asyncio.run(router._determine_strategy("what is machine learning?"))
        assert strategy == RetrievalStrategy.VECTOR

    def test_determine_strategy_graph(self):
        from contextweaver.retrieval.router import RetrievalRouter, RetrievalStrategy
        router = RetrievalRouter()
        import asyncio
        strategy = asyncio.run(router._determine_strategy("who wrote this paper?"))
        assert strategy == RetrievalStrategy.GRAPH

    def test_determine_strategy_hybrid(self):
        from contextweaver.retrieval.router import RetrievalRouter, RetrievalStrategy
        router = RetrievalRouter()
        import asyncio
        strategy = asyncio.run(router._determine_strategy("tell me about the system"))
        assert strategy == RetrievalStrategy.HYBRID


class TestGenerator:
    @pytest.mark.asyncio
    async def test_generate_mock(self):
        from contextweaver.generation.generator import Generator
        from contextweaver.retrieval.router import RetrievalResult

        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = "This is a test answer."

        mock_client = AsyncMock()
        mock_client.chat.completions.create = AsyncMock(return_value=mock_response)

        with patch("openai.AsyncOpenAI", return_value=mock_client):
            gen = Generator()
            contexts = [
                RetrievalResult(
                    content="Test content about AI.",
                    source="test_doc",
                    score=0.9,
                    retrieval_method="vector",
                )
            ]
            result = await gen.generate("What is AI?", contexts)
            assert result.answer == "This is a test answer."
            assert len(result.sources) == 1
            assert result.confidence > 0

    @pytest.mark.asyncio
    async def test_generate_no_contexts(self):
        from contextweaver.generation.generator import Generator

        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = "No information available."

        mock_client = AsyncMock()
        mock_client.chat.completions.create = AsyncMock(return_value=mock_response)

        with patch("openai.AsyncOpenAI", return_value=mock_client):
            gen = Generator()
            result = await gen.generate("What is AI?", [])
            assert result.confidence == 0.0


class TestEvalHarness:
    def test_load_dataset(self):
        from contextweaver.eval.harness import EvalHarness

        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
            json.dump([
                {"question": "Q1", "expected_answer": "A1", "context": ["C1"]},
                {"question": "Q2", "expected_answer": "A2", "context": ["C2"]},
            ], f)
            tmp_path = Path(f.name)

        try:
            harness = EvalHarness()
            cases = harness.load_dataset(tmp_path)
            assert len(cases) == 2
            assert cases[0].question == "Q1"
        finally:
            tmp_path.unlink()

    def test_compute_metrics(self):
        from contextweaver.eval.harness import EvalHarness, EvalResult, EvalCase

        harness = EvalHarness()
        results = [
            EvalResult(
                case=EvalCase(question="Q1", expected_answer="A1"),
                actual_answer="A1",
                faithfulness=0.9,
                relevance=0.85,
                context_recall=0.8,
                latency_ms=100,
            ),
            EvalResult(
                case=EvalCase(question="Q2", expected_answer="A2"),
                actual_answer="A2",
                faithfulness=0.95,
                relevance=0.9,
                context_recall=0.85,
                latency_ms=150,
            ),
        ]
        metrics = harness._compute_metrics(results)
        assert metrics["num_cases"] == 2
        assert 0.9 <= metrics["faithfulness"] <= 0.95
        assert metrics["pass_rate"] == 1.0

    def test_compute_metrics_empty(self):
        from contextweaver.eval.harness import EvalHarness
        harness = EvalHarness()
        assert harness._compute_metrics([]) == {}


class TestGraphSchema:
    def test_schema_constants(self):
        from contextweaver.graph.schema import SCHEMA_CONSTRAINTS, SEED_QUERIES
        assert len(SCHEMA_CONSTRAINTS) >= 4
        assert len(SEED_QUERIES) >= 1
        for q in SCHEMA_CONSTRAINTS:
            assert "CREATE" in q.upper()


class TestConfig:
    def test_settings_defaults(self):
        from contextweaver.config import settings
        assert settings.app_env in ("development", "production", "testing")
        assert settings.embedding_dim == 1024
        assert settings.llm_model == "gpt-4o-mini"


class TestMonitoring:
    def test_metrics_recording(self):
        from contextweaver.monitoring import Metrics

        m = Metrics()
        m.record_query("vector", 50.0)
        m.record_query("graph", 75.0)
        m.record_error(100.0)

        assert m.request_count == 3
        assert m.error_count == 1
        assert m.queries_by_strategy["vector"] == 1
        assert m.avg_latency_ms == pytest.approx(75.0, rel=0.1)

    def test_metrics_to_dict(self):
        from contextweaver.monitoring import Metrics

        m = Metrics()
        m.record_ingest()
        d = m.to_dict()
        assert "total_requests" in d
        assert "uptime_seconds" in d
        assert d["ingest_count"] == 1
