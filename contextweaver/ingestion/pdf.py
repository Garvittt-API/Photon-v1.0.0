import fitz  # PyMuPDF
from pathlib import Path

from contextweaver.ingestion.base import BaseIngestion, ContentType, ExtractedContent


class PDFIngestion(BaseIngestion):
    def can_handle(self, file_path: Path) -> bool:
        return file_path.suffix.lower() == ".pdf"

    async def extract(self, file_path: Path) -> ExtractedContent:
        doc = fitz.open(str(file_path))

        pages_text = []
        tables = []
        metadata = {
            "page_count": len(doc),
            "title": doc.metadata.get("title", ""),
            "author": doc.metadata.get("author", ""),
        }

        for page_num in range(len(doc)):
            page = doc[page_num]

            # Extract text
            text = page.get_text("text")
            if text.strip():
                pages_text.append(text)

            # Extract tables
            page_tables = page.find_tables()
            for table in page_tables:
                tables.append(table.extract())

            # Extract images with captions (via OCR-like extraction)
            image_list = page.get_images(full=True)
            for img_index, img in enumerate(image_list):
                xref = img[0]
                base_image = doc.extract_image(xref)
                if base_image:
                    metadata[f"image_{page_num}_{img_index}"] = {
                        "width": base_image["width"],
                        "height": base_image["height"],
                        "ext": base_image["ext"],
                    }

        doc.close()

        full_text = "\n\n".join(pages_text)

        return ExtractedContent(
            content_type=ContentType.PDF,
            text=full_text,
            metadata=metadata,
            tables=tables,
        )
