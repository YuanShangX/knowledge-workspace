import asyncio
import logging
import re
from functools import lru_cache
from pathlib import Path

from app.core.settings import settings
from app.models import Document
from app.services import storage
from app.services.preview import preview

from .chunker import Page
from .mineru import parse_page

log = logging.getLogger(__name__)


@lru_cache
def ocr():
    from rapidocr_onnxruntime import RapidOCR

    return RapidOCR(intra_op_num_threads=settings().inference_threads, inter_op_num_threads=1)


def inspect_pages(file: Path) -> list[tuple[str, bool, bool]]:
    import pymupdf

    with storage.pdf_lock:
        import pymupdf4llm

        pymupdf4llm.use_layout(False)
        with pymupdf.open(file) as pdf:
            flags = []
            for page in pdf:
                text = page.get_text().strip()
                scans = bool(page.get_images()) and len(text) < 60 or "\ufffd" in text
                math = len(re.findall(r"[∑∂∫√∏≈∞≠≤≥⇒∇∈⊂∝±]", text)) >= 2
                blocks = [b for b in page.get_text("blocks") if b[6] == 0 and len(b[4]) > 25]
                left = sum(b[2] < page.rect.width * 0.56 for b in blocks)
                right = sum(b[0] > page.rect.width * 0.44 for b in blocks)
                flags.append((scans, math or min(left, right) >= 2))
            try:
                rendered = pymupdf4llm.to_markdown(
                    pdf, page_chunks=True, show_progress=False, ignore_images=True
                )
                texts = [r["text"].strip() for r in rendered]
            except Exception:
                log.warning("PDF markdown extraction failed, using plain text layout")
                texts = [p.get_text(sort=True).strip() for p in pdf]
            return [
                (text, scan, complex_layout)
                for text, (scan, complex_layout) in zip(texts, flags, strict=True)
            ]


def encoded_page(path: Path, number: int, as_pdf: bool) -> bytes:
    import pymupdf

    with storage.pdf_lock, pymupdf.open(path) as pdf:
        if as_pdf:
            with pymupdf.open() as sub:
                sub.insert_pdf(pdf, from_page=number - 1, to_page=number - 1)
                return sub.tobytes(garbage=4, deflate=True)
        page = pdf[number - 1]
        scale = min(2.5, 2200 / max(page.rect.width, page.rect.height))
        return page.get_pixmap(matrix=pymupdf.Matrix(scale, scale), alpha=False).tobytes("png")


def local_ocr(path: Path, number: int) -> str:
    rows, _ = ocr()(encoded_page(path, number, False))
    return "\n".join(text for _, text, confidence in rows or [] if confidence >= 0.5)


def word_markdown(path: Path) -> str:
    from docx import Document as Word
    from docx.text.paragraph import Paragraph

    lines = []
    for block in Word(path).iter_inner_content():
        if isinstance(block, Paragraph):
            title = re.search(r"Heading (\d)", block.style.name)
            lines.append(("#" * int(title[1]) + " " if title else "") + block.text)
        else:
            for index, row in enumerate(block.rows):
                lines.append("| " + " | ".join(c.text for c in row.cells) + " |")
                if not index:
                    lines.append("|---" * len(row.cells) + "|")
    return "\n\n".join(lines)


async def parse(doc: Document) -> list[Page]:
    source = storage.existing(doc.user_id, doc.storage_path)
    if doc.file_type == "md":
        return [
            Page(None, await asyncio.to_thread(source.read_text, encoding="utf-8-sig"), "markdown")
        ]
    if doc.file_type == "docx":
        import shutil

        if not shutil.which("soffice"):
            return [Page(None, await asyncio.to_thread(word_markdown, source), "python-docx")]
    path, _ = await preview(doc)
    pages = []
    for number, (text, scanned, complex_layout) in enumerate(
        await asyncio.to_thread(inspect_pages, path), 1
    ):
        method = "pymupdf4llm"
        if (scanned or complex_layout or not text) and (
            settings().mineru_url or settings().mineru_token
        ):
            try:
                md = await parse_page(await asyncio.to_thread(encoded_page, path, number, True))
                if md:
                    text = md
                    method = "mineru"
            except Exception as exc:
                log.warning("MinerU unavailable (%s), using local extraction", type(exc).__name__)
        if (scanned or not text) and method != "mineru":
            content = await asyncio.to_thread(local_ocr, path, number)
            if content:
                text = content
                method = "rapidocr"
        pages.append(Page(number, text, method))
    return pages
