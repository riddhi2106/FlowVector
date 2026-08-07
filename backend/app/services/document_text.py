import io
from pathlib import Path

from app.core.sanitize import sanitize_text

SUPPORTED_MIME_TYPES = {
    "application/pdf",
    "image/png",
    "image/jpeg",
    "image/jpg",
    "image/webp",
    "image/tiff",
}


def guess_mime(filename: str, content_type: str | None) -> str:
    if content_type and content_type.split(";")[0] in SUPPORTED_MIME_TYPES:
        return content_type.split(";")[0]
    ext = Path(filename).suffix.lower()
    mapping = {
        ".pdf": "application/pdf",
        ".png": "image/png",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".webp": "image/webp",
        ".tif": "image/tiff",
        ".tiff": "image/tiff",
    }
    return mapping.get(ext, content_type or "application/octet-stream")


def extract_text_from_pdf(content: bytes) -> tuple[str, int]:
    import pdfplumber

    pages: list[str] = []
    with pdfplumber.open(io.BytesIO(content)) as pdf:
        for page in pdf.pages:
            text = page.extract_text() or ""
            pages.append(text.strip())
    combined = "\n\n".join(p for p in pages if p)
    return sanitize_text(combined) or "", len(pages)


def extract_text_from_image(content: bytes) -> tuple[str, int]:
    try:
        import pytesseract
        from PIL import Image
    except ImportError as exc:
        raise ValueError(
            "Image OCR requires Pillow and pytesseract. Install with: pip install pillow pytesseract "
            "(and install Tesseract on your system)."
        ) from exc

    image = Image.open(io.BytesIO(content))
    text = pytesseract.image_to_string(image)
    return sanitize_text(text.strip()) or "", 1


def extract_document_text(content: bytes, mime_type: str) -> tuple[str, int]:
    if mime_type == "application/pdf":
        text, page_count = extract_text_from_pdf(content)
        if not text.strip():
            raise ValueError(
                "No text found in PDF. Scanned PDFs may require OCR — try uploading as PNG/JPG."
            )
        return text, page_count

    if mime_type.startswith("image/"):
        return extract_text_from_image(content)

    raise ValueError(f"Unsupported file type: {mime_type}")
