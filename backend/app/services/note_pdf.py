"""Offline print rendering, using the same React Markdown and print CSS as the editor."""

import asyncio
import json
import os
import shutil
import subprocess

from fastapi import HTTPException

from app.core.config import WORKSPACE
from app.core.settings import settings

_FRONTEND = WORKSPACE / "frontend"
_SLOTS = asyncio.Semaphore(2)


def _render(title: str, content: str) -> bytes:
    node = shutil.which("node")
    unavailable = "直接下载暂不可用，请使用“打印 / 另存为 PDF”"
    if not node or not (_FRONTEND / "node_modules/playwright-core").is_dir():
        raise HTTPException(503, unavailable)
    # The child only needs browser, font and temporary directory locations.
    keys = {
        "PATH",
        "SYSTEMROOT",
        "SYSTEMDRIVE",
        "WINDIR",
        "TEMP",
        "TMP",
        "TMPDIR",
        "HOME",
        "USERPROFILE",
        "PROGRAMFILES",
        "PROGRAMFILES(X86)",
        "PROGRAMW6432",
        "LOCALAPPDATA",
        "APPDATA",
        "PLAYWRIGHT_BROWSERS_PATH",
        "LANG",
        "LC_ALL",
        "XDG_CACHE_HOME",
    }
    env = {k: v for k, v in os.environ.items() if k.upper() in keys}
    env["NODE_ENV"] = "production"
    if channel := settings().pdf_browser_channel:
        env["PDF_BROWSER_CHANNEL"] = channel
    payload = json.dumps({"title": title, "content_md": content}, ensure_ascii=False).encode()
    try:
        result = subprocess.run(
            [node, "scripts/export-pdf.mjs"],
            input=payload,
            cwd=_FRONTEND,
            env=env,
            capture_output=True,
            check=True,
            timeout=60,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except subprocess.TimeoutExpired as exc:
        raise HTTPException(504, "导出超时，请缩短笔记或使用浏览器打印") from exc
    except (OSError, subprocess.SubprocessError) as exc:
        raise HTTPException(503, unavailable) from exc
    if not result.stdout.startswith(b"%PDF-") or not result.stdout.rstrip().endswith(b"%%EOF"):
        raise HTTPException(502, "PDF 文件生成异常，请重试或使用浏览器打印")
    return result.stdout


async def export_pdf(title: str, content: str) -> bytes:
    if _SLOTS.locked():
        raise HTTPException(429, "当前有其他笔记正在导出，请稍后重试")
    async with _SLOTS:
        return await asyncio.to_thread(_render, title, content)
