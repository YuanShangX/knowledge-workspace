"""All persisted paths are workspace-relative and server-generated."""

import logging
import threading
import zipfile
from pathlib import Path
from typing import BinaryIO
from uuid import uuid4

from fastapi import HTTPException

from app.core.settings import settings

log = logging.getLogger(__name__)
# PyMuPDF owns process-global state. Do not run its calls in concurrent threads.
pdf_lock = threading.RLock()


def resolve(user_id: int, relative: str) -> Path:
    root = settings().storage_root.resolve()
    path = (root / relative).resolve()
    if not path.is_relative_to(root / str(user_id)):
        raise HTTPException(404, "资源不可用")
    return path


def new_path(user_id: int, category: str, suffix: str) -> str:
    return f"{user_id}/{category}/{uuid4().hex}.{suffix}"


def existing(user_id: int, relative: str) -> Path:
    path = resolve(user_id, relative)
    if not path.is_file():
        raise HTTPException(404, "文件已丢失，请重新上传")
    return path


def cleanup(user_id: int, paths: list[str]) -> None:
    for relative in paths:
        try:
            resolve(user_id, relative).unlink(missing_ok=True)
        except (OSError, HTTPException):
            log.warning("Unable to remove file for user %s", user_id)


def write_upload(user_id: int, relative: str, src: BinaryIO, remaining: int) -> int:
    path = resolve(user_id, relative)
    path.parent.mkdir(parents=True, exist_ok=True)
    limit = settings().file_limit_mb * 1024**2
    size = 0
    with path.open("xb") as out:
        while block := src.read(1024 * 1024):
            size += len(block)
            if size > limit or size > remaining:
                raise HTTPException(
                    413,
                    f"单文件最多 {settings().file_limit_mb} MB，每批最多 {settings().batch_limit_mb} MB",
                )
            out.write(block)
    if not size:
        raise HTTPException(422, "无法上传空文件")
    return size


def inspect_document(path: Path, kind: str) -> int | None:
    try:
        if kind == "md":
            if b"\x00" in path.read_bytes() or not path.read_text(encoding="utf-8-sig").strip():
                raise ValueError
        elif kind == "pdf":
            import pymupdf

            # Failed opens can retain the OS handle in the exception traceback on Windows.
            with pdf_lock, pymupdf.open(stream=path.read_bytes(), filetype="pdf") as pdf:
                if not pdf.is_pdf or pdf.needs_pass or not pdf.page_count:
                    raise ValueError
                return pdf.page_count
        elif kind == "docx":
            from docx import Document

            with zipfile.ZipFile(path) as archive:
                if (
                    sum(i.file_size for i in archive.infolist())
                    > settings().batch_limit_mb * 1024**2
                    or "word/document.xml" not in archive.namelist()
                ):
                    raise ValueError
            with path.open("rb") as source:
                Document(source)
        else:
            raise ValueError
    except Exception as exc:
        raise HTTPException(422, "文档损坏、加密或格式不符，Markdown 请使用 UTF-8 编码") from exc
    return None
