import asyncio
from pathlib import Path

from contextweaver.ingestion.base import BaseIngestion, ContentType, ExtractedContent
from contextweaver.config import settings


class AudioIngestion(BaseIngestion):
    def can_handle(self, file_path: Path) -> bool:
        return file_path.suffix.lower() in {".mp3", ".wav", ".m4a", ".ogg", ".flac"}

    async def extract(self, file_path: Path) -> ExtractedContent:
        import whisper

        model = whisper.load_model("large-v3")

        result = await asyncio.to_thread(
            model.transcribe,
            str(file_path),
            language=None,  # auto-detect
            task="transcribe",
        )

        segments = []
        full_text_parts = []
        for seg in result["segments"]:
            full_text_parts.append(seg["text"].strip())
            segments.append(
                {
                    "start": seg["start"],
                    "end": seg["end"],
                    "text": seg["text"].strip(),
                }
            )

        metadata = {
            "language": result.get("language", "unknown"),
            "duration_seconds": segments[-1]["end"] if segments else 0,
            "segment_count": len(segments),
        }

        return ExtractedContent(
            content_type=ContentType.AUDIO,
            text="\n".join(full_text_parts),
            metadata=metadata,
        )
