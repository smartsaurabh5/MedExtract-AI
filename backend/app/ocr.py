"""Bounded PDF/image ingestion. Native PDF text is preferred, scanned pages use OCR."""
import csv
import io
import os
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

import fitz
from PIL import Image, ImageOps

MAX_BYTES = 8 * 1024 * 1024
MAX_PAGES = 5
MAX_PIXELS = 16_000_000
Image.MAX_IMAGE_PIXELS = MAX_PIXELS

@dataclass
class PageText:
    page: int
    text: str
    method: str
    ocr_confidence: float | None

def preprocess(image: Image.Image) -> Image.Image:
    image = ImageOps.exif_transpose(image).convert("L")
    if image.width * image.height > MAX_PIXELS:
        raise ValueError("Image exceeds the 16 megapixel limit.")
    image.thumbnail((2400, 2400))
    # Use OpenCV when installed; Pillow is a dependency-light fallback.
    try:
        import cv2
        import numpy as np
        gray = np.array(image)
        gray = cv2.GaussianBlur(gray, (3, 3), 0)
        return Image.fromarray(cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[1])
    except ImportError:
        return ImageOps.autocontrast(image)

def scan(image: Image.Image, page: int) -> PageText:
    binary = os.getenv("TESSERACT_CMD") or shutil.which("tesseract")
    if not binary:
        raise RuntimeError("Tesseract is unavailable. Install the Tesseract executable.")
    with tempfile.TemporaryDirectory() as tmp:
        source = Path(tmp) / "page.png"
        preprocess(image).save(source)
        try:
            proc = subprocess.run(
                [binary, str(source), "stdout", "-l", "eng", "--psm", "6", "tsv"],
                capture_output=True, text=True, timeout=35, check=True,
            )
        except (subprocess.SubprocessError, OSError) as exc:
            raise RuntimeError("OCR could not complete on this page.") from exc
    lines: dict[tuple, list[str]] = {}
    scores = []
    for row in csv.DictReader(io.StringIO(proc.stdout), delimiter="\t"):
        word = (row.get("text") or "").strip()
        if not word:
            continue
        key = tuple(row.get(k) for k in ("block_num", "par_num", "line_num"))
        lines.setdefault(key, []).append(word)
        try:
            conf = float(row["conf"])
            if conf >= 0: scores.append(conf)
        except (ValueError, KeyError): pass
    return PageText(page, "\n".join(" ".join(words) for words in lines.values()), "tesseract",
                    round(sum(scores) / len(scores), 1) if scores else None)

def read_document(data: bytes) -> list[PageText]:
    if not data or len(data) > MAX_BYTES:
        raise ValueError("Choose a non-empty PDF or image smaller than 8 MB.")
    if data.startswith(b"%PDF"):
        with fitz.open(stream=data, filetype="pdf") as doc:
            if doc.needs_pass: raise ValueError("Password-protected PDFs are not supported.")
            if not 1 <= len(doc) <= MAX_PAGES: raise ValueError("PDFs must contain 1–5 pages.")
            pages = []
            for i, p in enumerate(doc):
                native = p.get_text("text").strip()
                if len(native) >= 30:
                    pages.append(PageText(i+1, native[:22000], "pdf_text", None))
                else:
                    if not (0 < p.rect.width <= 2000 and 0 < p.rect.height <= 2000):
                        raise ValueError("PDF page dimensions exceed the supported limit.")
                    scale = min(2.5, 2200/max(p.rect.width, p.rect.height))
                    pix = p.get_pixmap(matrix=fitz.Matrix(scale,scale), colorspace=fitz.csGRAY, alpha=False)
                    pages.append(scan(Image.frombytes("L",(pix.width,pix.height),pix.samples),i+1))
            return pages
    try:
        with Image.open(io.BytesIO(data)) as im:
            if im.format not in {"PNG", "JPEG", "WEBP"}:
                raise ValueError("Only PNG, JPG, WEBP and PDF are supported.")
            if im.width * im.height > MAX_PIXELS:
                raise ValueError("Image exceeds the 16 megapixel limit.")
            return [scan(im, 1)]
    except (Image.UnidentifiedImageError, Image.DecompressionBombError, OSError) as exc:
        raise ValueError("Invalid or oversized image. Use PNG, JPG, WEBP or PDF.") from exc
