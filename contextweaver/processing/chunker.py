from dataclasses import dataclass


@dataclass
class Chunk:
    content: str
    index: int
    content_type: str  # text, image_caption, audio_transcript
    metadata: dict


class TextChunker:
    def __init__(
        self,
        chunk_size: int = 512,
        overlap: int = 64,
        min_chunk_size: int = 50,
    ):
        self.chunk_size = chunk_size
        self.overlap = overlap
        self.min_chunk_size = min_chunk_size

    def chunk(
        self,
        text: str,
        content_type: str = "text",
        metadata: dict | None = None,
    ) -> list[Chunk]:
        if not text or len(text.strip()) < self.min_chunk_size:
            return []

        # Try to split on paragraphs first
        paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]

        chunks = []
        current_chunk = []
        current_length = 0

        for para in paragraphs:
            para_words = len(para.split())

            if current_length + para_words > self.chunk_size and current_chunk:
                chunk_text = " ".join(current_chunk)
                chunks.append(
                    Chunk(
                        content=chunk_text,
                        index=len(chunks),
                        content_type=content_type,
                        metadata=metadata or {},
                    )
                )

                # Keep overlap
                overlap_words = []
                overlap_count = 0
                for word in reversed(current_chunk):
                    word_len = len(word.split())
                    if overlap_count + word_len > self.overlap:
                        break
                    overlap_words.insert(0, word)
                    overlap_count += word_len

                current_chunk = overlap_words
                current_length = overlap_count

            current_chunk.append(para)
            current_length += para_words

        # Final chunk
        if current_chunk:
            chunk_text = " ".join(current_chunk)
            if len(chunk_text.strip()) >= self.min_chunk_size:
                chunks.append(
                    Chunk(
                        content=chunk_text,
                        index=len(chunks),
                        content_type=content_type,
                        metadata=metadata or {},
                    )
                )

        return chunks
