from pathlib import Path
import asyncio
from dataclasses import dataclass

from contextweaver.ingestion.base import (
    BaseIngestion,
    ContentType,
    ExtractedContent,
    detect_content_type,
)
from contextweaver.ingestion.pdf import PDFIngestion
from contextweaver.ingestion.audio import AudioIngestion
from contextweaver.ingestion.image import ImageIngestion


@dataclass
class IngestionResult:
    content: ExtractedContent
    chunks: list[str]
    entities: list[dict]
    relations: list[dict]


class IngestionRouter:
    def __init__(self):
        self.processors: list[BaseIngestion] = [
            PDFIngestion(),
            AudioIngestion(),
            ImageIngestion(),
        ]

    def _get_processor(self, file_path: Path) -> BaseIngestion | None:
        for processor in self.processors:
            if processor.can_handle(file_path):
                return processor
        return None

    async def ingest(self, file_path: Path) -> IngestionResult:
        content_type = detect_content_type(file_path)

        # Get appropriate processor
        processor = self._get_processor(file_path)
        if processor is None:
            # Fallback to text extraction
            text = file_path.read_text(encoding="utf-8", errors="ignore")
            content = ExtractedContent(
                content_type=ContentType.TEXT,
                text=text,
                metadata={"filename": file_path.name},
            )
        else:
            content = await processor.extract(file_path)

        # Chunk the extracted text
        chunks = self._chunk_text(content.text)

        # Extract entities and relations (placeholder - will be implemented)
        entities = []
        relations = []

        return IngestionResult(
            content=content,
            chunks=chunks,
            entities=entities,
            relations=relations,
        )

    def _chunk_text(
        self,
        text: str,
        chunk_size: int = 512,
        overlap: int = 64,
    ) -> list[str]:
        if not text:
            return []

        words = text.split()
        chunks = []

        for i in range(0, len(words), chunk_size - overlap):
            chunk_words = words[i : i + chunk_size]
            chunk = " ".join(chunk_words)
            if chunk.strip():
                chunks.append(chunk)

        return chunks
