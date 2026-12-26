"""Store untouched originals. The model and SVG view share the exact same page geometry."""

import asyncio
from io import BytesIO
from pathlib import Path

from fastapi import HTTPException, UploadFile
from PIL import Image, ImageOps
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.settings import settings
from app.models import HomeworkSubmission
from app.services import storage


def inspect_file(path: Path, kind: str) -> int:
    if kind == "pdf":
        return storage.inspect_document(path, kind) or 0
    try:
        with Image.open(path) as img:
            if (
                img.format != ("PNG" if kind == "png" else "JPEG")
                or img.width * img.height > 50_000_000
            ):
                raise ValueError
            img.verify()
        with Image.open(path) as img:
            img.load()
    except Exception as exc:
        raise HTTPException(422, "图片损坏、格式不符或超过 5000 万像素") from exc
    return 1


async def upload(
    db: AsyncSession, uid: int, title: str, subject: str | None, files: list[UploadFile]
):
    if not title.strip() or not files:
        raise HTTPException(422, "请输入作业标题并选择文件")
    paths = []
    metadata = []
    remaining = settings().batch_limit_mb * 1024**2
    pages = 0
    try:
        for file in files:
            filename = Path((file.filename or "").replace("\\", "/")).name
            kind = Path(filename).suffix[1:].lower()
            if kind not in {"jpg", "jpeg", "png", "pdf"}:
                raise HTTPException(422, "仅支持 JPG、PNG 和 PDF 作业")
            relative = storage.new_path(uid, "homework", kind)
            paths.append(relative)
            size = await asyncio.to_thread(
                storage.write_upload, uid, relative, file.file, remaining
            )
            remaining -= size
            count = await asyncio.to_thread(inspect_file, storage.existing(uid, relative), kind)
            pages += count
            if pages > settings().grading_max_pages:
                raise HTTPException(
                    413, f"单次作业最多 {settings().grading_max_pages} 页，请分批上传"
                )
            metadata.append({"name": filename, "kind": kind, "pages": count, "path": relative})
        job = HomeworkSubmission(
            user_id=uid,
            title=title.strip(),
            subject=(subject or "").strip() or None,
            files=metadata,
        )
        db.add(job)
        await db.commit()
        return job
    except BaseException:
        await db.rollback()
        await asyncio.to_thread(storage.cleanup, uid, paths)
        raise


def pages_of(files: list[dict]) -> list[tuple[int, int]]:
    return [
        (idx, number) for idx, file in enumerate(files) for number in range(1, file["pages"] + 1)
    ]


def file_at(job: HomeworkSubmission, index: int) -> tuple[Path, dict]:
    if not 0 <= index < len(job.files):
        raise HTTPException(404, "作业文件不存在")
    file = job.files[index]
    return storage.existing(job.user_id, file["path"]), file


def render(job: HomeworkSubmission, index: int, number: int) -> bytes:
    path, file = file_at(job, index)
    if not 1 <= number <= file["pages"]:
        raise HTTPException(404, "作业页码不存在")
    edge = settings().grading_max_edge
    if file["kind"] == "pdf":
        import pymupdf

        with storage.pdf_lock, pymupdf.open(path) as pdf:
            page = pdf[number - 1]
            scale = edge / max(page.rect.width, page.rect.height)
            pixmap = page.get_pixmap(
                matrix=pymupdf.Matrix(scale, scale), colorspace=pymupdf.csRGB, alpha=False
            )
            return pixmap.tobytes("png")
    out = BytesIO()
    with Image.open(path) as original:
        photo = ImageOps.exif_transpose(original)
        photo.thumbnail((edge, edge), Image.Resampling.LANCZOS)
        if "A" in photo.getbands() or "transparency" in photo.info:
            rgba = photo.convert("RGBA")
            rgb = Image.new("RGB", rgba.size, "white")
            rgb.paste(rgba, mask=rgba.getchannel("A"))
        else:
            rgb = photo.convert("RGB")
        rgb.save(out, format="PNG")
    return out.getvalue()
