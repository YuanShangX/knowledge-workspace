"""Run Playwright, Vite and Uvicorn against a fresh test database and temporary storage."""

import os
import secrets
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

import uvicorn
from alembic import command
from alembic.config import Config
from docx import Document

from app.core.config import WORKSPACE, get_settings
from scripts.setup_checkpoints import setup_checkpoints
from scripts.test_database import temporary_database


def main():
    with temporary_database() as db, tempfile.TemporaryDirectory(prefix="kw-e2e-") as files:
        os.environ.update(
            DB_NAME=db.db_name,
            STORAGE_ROOT=files,
            JWT_SECRET=secrets.token_urlsafe(48),
            COOKIE_SECURE="false",
        )
        get_settings.cache_clear()
        assert get_settings().db_name == db.db_name
        command.upgrade(Config(str(WORKSPACE / "backend" / "alembic.ini")), "head")
        setup_checkpoints(db)
        import asyncio

        from scripts.import_exams import DEFAULT_DIR, load

        asyncio.run(load(DEFAULT_DIR))
        server = uvicorn.Server(
            uvicorn.Config("app.main:app", host="127.0.0.1", port=0, log_level="warning")
        )
        thread = threading.Thread(target=server.run, daemon=True)
        thread.start()
        try:
            until = time.monotonic() + 90
            while not server.started and thread.is_alive() and time.monotonic() < until:
                time.sleep(0.1)
            if not server.started:
                raise RuntimeError("测试服务器启动失败")
            port = server.servers[0].sockets[0].getsockname()[1]
            env = {
                k: v
                for k, v in os.environ.items()
                if k.upper()
                not in {
                    "PGPASSWORD",
                    "DB_PASSWORD",
                    "POSTGRES_PASSWORD",
                    "JWT_SECRET",
                    "LLM_API_KEY",
                    "MINERU_TOKEN",
                    "EMBEDDING_API_KEY",
                    "PGPASSFILE",
                }
            }
            from tests.test_library_api import pdf_data

            sample = Path(files) / "教材.pdf"
            sample.write_bytes(pdf_data())
            word_file = Path(files) / "操作系统讲义.docx"
            word = Document()
            word.add_heading("进程调度", 1)
            word.add_paragraph("Operating systems")
            word.add_page_break()
            word.add_heading("进程同步", 1)
            word.add_paragraph("Semaphore and mutual exclusion")
            word.save(word_file)
            env["KW_TEST_WORD"] = str(word_file)
            env["KW_WORD_PAGES"] = "1" if shutil.which("soffice") else "0"
            if env.get("KW_LIVE_AI") != "1":
                env.pop("KW_LIVE_AI", None)
            else:
                import pymupdf

                exercise = Path(files) / "两页计算.pdf"
                with pymupdf.open() as pdf:
                    for equation in ["1) 12 + 8 = 20", "2) 7 + 5 = 15"]:
                        sheet = pdf.new_page(width=460, height=280)
                        sheet.insert_text((55, 106), equation, fontsize=32)
                    pdf.save(exercise)
                env["KW_TEST_WORKSHEET"] = str(exercise)
            env.update(API_ORIGIN=f"http://127.0.0.1:{port}", KW_E2E="1", KW_TEST_PDF=str(sample))
            return subprocess.call(
                [
                    "node",
                    str(Path("node_modules") / "@playwright" / "test" / "cli.js"),
                    "test",
                    *sys.argv[1:],
                ],
                cwd=WORKSPACE / "frontend",
                env=env,
            )
        finally:
            server.should_exit = True
            thread.join(timeout=60)


if __name__ == "__main__":
    sys.exit(main())
