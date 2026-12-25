"""Get text out of a file: the PDF's own text layer when it has one, OCR otherwise."""

from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path
from typing import Tuple

import pdfplumber

IMAGE_TYPES = {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp", ".webp"}
SUPPORTED = {".pdf"} | IMAGE_TYPES
MIN_TEXT_CHARS = 40  # a page with less text than this is treated as a scan


def _ocr_image(path: Path) -> str:
    import pytesseract
    from PIL import Image

    with Image.open(path) as img:
        return pytesseract.image_to_string(img.convert("L"), config="--psm 6")


def _ocr_pdf(path: Path) -> str:
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(["pdftoppm", "-r", "300", "-png", str(path), f"{tmp}/page"], check=True,
                       capture_output=True)
        pages = sorted(Path(tmp).glob("page*.png"))
        return "\n".join(_ocr_image(p) for p in pages)


def read_text(path: str | Path) -> Tuple[str, str]:
    """Return (text, source) where source is "text" or "ocr"."""
    path = Path(path)
    suffix = path.suffix.lower()
    if suffix not in SUPPORTED:
        raise ValueError(f"Unsupported file type: {suffix}")
    if suffix in IMAGE_TYPES:
        return _ocr_image(path), "ocr"
    with pdfplumber.open(path) as pdf:
        text = "\n".join((page.extract_text() or "") for page in pdf.pages)
    if len(text.strip()) >= MIN_TEXT_CHARS:
        return text, "text"
    return _ocr_pdf(path), "ocr"
