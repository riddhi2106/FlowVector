"""Document text extraction: layout-aware PDF parsing + high-quality OCR."""

from __future__ import annotations

import io
import re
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

# Minimum quality score before we re-OCR a PDF page (0–1).
_OCR_QUALITY_THRESHOLD = 0.35
# Stop trying alternate OCR modes once quality clears this.
_OCR_GOOD_ENOUGH = 0.50
# Fast OCR render — still enough for statements/invoices.
_PDF_RENDER_DPI = 150
# LLM prompts only use a few thousand chars — stop extracting past this.
_TEXT_CHAR_BUDGET = 8_000
# If plain PDF text is this good, skip tables/OCR entirely.
_FAST_TEXT_QUALITY = 0.55
_FAST_TEXT_MIN_CHARS = 80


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


def text_quality_score(text: str) -> float:
    """Heuristic: share of useful characters (letters, digits, common punctuation)."""
    if not text or not text.strip():
        return 0.0
    useful = sum(
        1
        for ch in text
        if ch.isalnum() or ch in ".,/-:$%() "
    )
    return useful / len(text)


def _preprocess_image_for_ocr(image: "Image.Image") -> "Image.Image":
    from PIL import Image, ImageFilter, ImageOps

    gray = image.convert("L")
    gray = ImageOps.autocontrast(gray, cutoff=2)
    gray = gray.filter(ImageFilter.SHARPEN)

    width, height = gray.size
    min_dim = min(width, height)
    # Upscale only when very small — large scans are already slow enough.
    if min_dim < 1200:
        scale = 1200 / min_dim
        gray = gray.resize(
            (int(width * scale), int(height * scale)),
            Image.Resampling.LANCZOS,
        )
    return gray


def _ocr_image(image: "Image.Image") -> str:
    import pytesseract

    prepped = _preprocess_image_for_ocr(image)
    # Single fast pass — multi-config OCR triples latency for little gain.
    raw = (
        pytesseract.image_to_string(
            prepped,
            config=r"--oem 3 --psm 6 -c preserve_interword_spaces=1",
        )
        or ""
    )
    return raw.strip()


def _format_table(table: list[list | None]) -> str:
    lines: list[str] = []
    for row in table:
        if not row:
            continue
        cells = [re.sub(r"\s+", " ", str(cell or "")).strip() for cell in row]
        if any(cells):
            lines.append(" | ".join(cells))
    return "\n".join(lines)


def _extract_words_as_lines(page, *, y_tolerance: float = 4) -> str:
    """Rebuild lines from word boxes — preserves column spacing better than plain extract_text."""
    words = page.extract_words(x_tolerance=2, keep_blank_chars=False) or []
    if not words:
        return ""

    words = sorted(words, key=lambda w: (round(w["top"] / y_tolerance), w["x0"]))
    lines: list[str] = []
    current_top: float | None = None
    current_words: list[dict] = []

    def flush() -> None:
        if not current_words:
            return
        parts: list[str] = []
        prev_x1 = 0.0
        for word in current_words:
            gap = word["x0"] - prev_x1
            if parts and gap > 18:
                parts.append("\t")
            elif parts and gap > 6:
                parts.append("  ")
            parts.append(word["text"])
            prev_x1 = word["x1"]
        lines.append("".join(parts))

    for word in words:
        top_bucket = round(word["top"] / y_tolerance)
        if current_top is None:
            current_top = top_bucket
        if top_bucket != current_top:
            flush()
            current_words = []
            current_top = top_bucket
        current_words.append(word)

    flush()
    return "\n".join(lines)


def _extract_pdf_page_text(page, page_index: int) -> str:
    # Fast path: plain text layer (most digital invoices/statements).
    plain = (page.extract_text() or "").strip()
    if (
        len(plain) >= _FAST_TEXT_MIN_CHARS
        and text_quality_score(plain) >= _FAST_TEXT_QUALITY
    ):
        return plain

    sections: list[str] = []
    layout_text = (
        page.extract_text(
            x_tolerance=1,
            y_tolerance=3,
            layout=True,
            keep_blank_chars=False,
        )
        or ""
    ).strip()
    if layout_text:
        sections.append(layout_text)
    elif plain:
        sections.append(plain)

    # Only rebuild word lines when layout text is weak.
    if text_quality_score("\n".join(sections)) < _FAST_TEXT_QUALITY:
        word_lines = _extract_words_as_lines(page)
        if word_lines and text_quality_score(word_lines) > text_quality_score(
            "\n".join(sections)
        ):
            sections.append(word_lines)

    combined = "\n\n".join(sections)
    # Skip expensive table parsing when we already have usable text.
    if text_quality_score(combined) < _FAST_TEXT_QUALITY:
        tables = page.extract_tables() or []
        for table_index, table in enumerate(tables, start=1):
            formatted = _format_table(table)
            if formatted:
                sections.append(f"[Table {page_index + 1}.{table_index}]\n{formatted}")
        combined = "\n\n".join(sections)

    if text_quality_score(combined) < _OCR_QUALITY_THRESHOLD:
        ocr_text = _ocr_pdf_page_image(page)
        if ocr_text and text_quality_score(ocr_text) > text_quality_score(combined):
            combined = ocr_text

    return combined.strip()


def _ocr_pdf_page_image(page) -> str:
    try:
        rendered = page.to_image(resolution=_PDF_RENDER_DPI)
        return _ocr_image(rendered.original)
    except Exception:
        return ""


def extract_text_from_pdf(content: bytes) -> tuple[str, int]:
    import pdfplumber

    page_parts: list[str] = []
    with pdfplumber.open(io.BytesIO(content)) as pdf:
        page_count = len(pdf.pages)
        total_chars = 0
        for index, page in enumerate(pdf.pages):
            page_text = _extract_pdf_page_text(page, index)
            if page_text:
                page_parts.append(f"--- Page {index + 1} ---\n{page_text}")
                total_chars += len(page_text)
            # LLM only sees ~12k chars — skip remaining pages once we have enough.
            if total_chars >= _TEXT_CHAR_BUDGET:
                break

    combined = "\n\n".join(page_parts)
    return sanitize_text(combined) or "", page_count


def extract_text_from_image(content: bytes) -> tuple[str, int]:
    try:
        from PIL import Image
    except ImportError as exc:
        raise ValueError(
            "Image OCR requires Pillow and pytesseract. Install with: pip install pillow pytesseract "
            "(and install Tesseract on your system)."
        ) from exc

    image = Image.open(io.BytesIO(content))
    text = _ocr_image(image)
    return sanitize_text(text) or "", 1


def extract_document_text(content: bytes, mime_type: str) -> tuple[str, int]:
    if mime_type == "application/pdf":
        text, page_count = extract_text_from_pdf(content)
        if not text.strip():
            raise ValueError(
                "No text could be extracted from this PDF. "
                "Ensure Tesseract is installed on the server for scanned statements."
            )
        return text, page_count

    if mime_type.startswith("image/"):
        text, page_count = extract_text_from_image(content)
        if not text.strip():
            raise ValueError("No text could be extracted from this image.")
        return text, page_count

    raise ValueError(f"Unsupported file type: {mime_type}")
