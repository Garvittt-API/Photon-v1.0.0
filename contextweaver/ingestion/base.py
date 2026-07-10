from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path


class ContentType(str, Enum):
    PDF = "pdf"
    IMAGE = "image"
    AUDIO = "audio"
    TEXT = "text"


@dataclass
class ExtractedContent:
    content_type: ContentType
    text: str
    metadata: dict = field(default_factory=dict)
    chunks: list[str] = field(default_factory=list)
    image_captions: list[str] = field(default_factory=list)
    tables: list[list[list[str]]] = field(default_factory=list)


class BaseIngestion(ABC):
    @abstractmethod
    async def extract(self, file_path: Path) -> ExtractedContent:
        ...

    @abstractmethod
    def can_handle(self, file_path: Path) -> bool:
        ...


def detect_content_type(file_path: Path) -> ContentType:
    suffix = file_path.suffix.lower()
    mapping = {
        ".pdf": ContentType.PDF,
        ".png": ContentType.IMAGE,
        ".jpg": ContentType.IMAGE,
        ".jpeg": ContentType.IMAGE,
        ".gif": ContentType.IMAGE,
        ".webp": ContentType.IMAGE,
        ".mp3": ContentType.AUDIO,
        ".wav": ContentType.AUDIO,
        ".m4a": ContentType.AUDIO,
        ".ogg": ContentType.AUDIO,
        ".flac": ContentType.AUDIO,
        ".txt": ContentType.TEXT,
        ".md": ContentType.TEXT,
    }
    return mapping.get(suffix, ContentType.TEXT)
