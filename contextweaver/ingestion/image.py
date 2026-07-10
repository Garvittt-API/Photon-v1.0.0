import asyncio
from pathlib import Path

from contextweaver.ingestion.base import BaseIngestion, ContentType, ExtractedContent
from contextweaver.config import settings


class ImageIngestion(BaseIngestion):
    def can_handle(self, file_path: Path) -> bool:
        return file_path.suffix.lower() in {".png", ".jpg", ".jpeg", ".gif", ".webp"}

    async def extract(self, file_path: Path) -> ExtractedContent:
        from PIL import Image
        import base64

        img = Image.open(file_path)

        # Resize for API efficiency
        max_size = 1024
        if max(img.size) > max_size:
            img.thumbnail((max_size, max_size))

        # Convert to base64 for vision API
        import io

        buffer = io.BytesIO()
        img.save(buffer, format="PNG")
        img_base64 = base64.b64encode(buffer.getvalue()).decode()

        # Use vision model for captioning + OCR
        caption = await self._caption_image(img_base64, file_path.name)

        metadata = {
            "width": img.size[0],
            "height": img.size[1],
            "format": img.format or "unknown",
            "mode": img.mode,
        }

        return ExtractedContent(
            content_type=ContentType.IMAGE,
            text=caption,
            metadata=metadata,
        )

    async def _caption_image(self, img_base64: str, filename: str) -> str:
        from openai import AsyncOpenAI

        client = AsyncOpenAI(
            api_key=settings.openai_api_key,
            base_url=settings.openai_base_url,
        )

        response = await client.chat.completions.create(
            model=settings.llm_model,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "text",
                            "text": (
                                "Analyze this image in detail. Provide:\n"
                                "1. A comprehensive description of what you see\n"
                                "2. Any text visible (OCR)\n"
                                "3. Any charts, graphs, or data visualizations - describe the data\n"
                                "4. Key entities, people, objects, or concepts\n"
                                "5. Any document structure (headers, sections, lists)\n\n"
                                "Be thorough - this will be used for search indexing."
                            ),
                        },
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/png;base64,{img_base64}",
                            },
                        },
                    ],
                }
            ],
            max_tokens=1000,
        )

        return response.choices[0].message.content or ""
