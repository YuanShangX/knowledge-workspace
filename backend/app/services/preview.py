"""Use a separate LibreOffice profile and output directory for each conversion."""

import asyncio
import shutil
import subprocess
import tempfile
from pathlib import Path

from fastapi import HTTPException

from app.models import Document
from app.services import storage


def convert(source: Path, output: Path) -> int:
    if not output.exists():
        binary = shutil.which("soffice")
        if not binary:
            raise HTTPException(503, "未找到 LibreOffice，请使用 Word 原文预览")
        with tempfile.TemporaryDirectory(dir=output.parent) as root:
            folder = Path(root)
            try:
                subprocess.run(
                    [
                        binary,
                        "-env:UserInstallation=" + (folder / "profile").as_uri(),
                        "--headless",
                        "--norestore",
                        "--convert-to",
                        "pdf",
                        "--outdir",
                        root,
                        str(source),
                    ],
                    timeout=90,
                    check=True,
                    capture_output=True,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
                (folder / (source.stem + ".pdf")).replace(output)
            except (subprocess.SubprocessError, OSError) as exc:
                raise HTTPException(422, "无法转换为 PDF，请使用 Word 原文预览") from exc
    return storage.inspect_document(output, "pdf")


async def preview(doc: Document) -> tuple[Path, int]:
    if doc.file_type == "md":
        raise HTTPException(422, "Markdown 文件没有固定分页")
    path = storage.existing(doc.user_id, doc.storage_path)
    if doc.file_type == "pdf":
        return path, doc.page_count or await asyncio.to_thread(
            storage.inspect_document, path, "pdf"
        )
    output = storage.resolve(doc.user_id, doc.storage_path + ".pdf")
    count = await asyncio.to_thread(convert, path, output)
    if not path.exists():
        output.unlink(missing_ok=True)
        raise HTTPException(404, "文档已删除")
    return output, count
