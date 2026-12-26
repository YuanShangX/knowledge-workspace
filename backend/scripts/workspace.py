"""Local single-process Uvicorn with a Vite child and a cooperative shutdown marker."""

import argparse
import asyncio
import os
import shutil
import socket
import subprocess
import sys
import webbrowser
from contextlib import contextmanager
from uuid import uuid4
from zoneinfo import ZoneInfo

import httpx
import uvicorn

from app.core.config import WORKSPACE
from app.core.settings import settings
from scripts.check_db import main as check_database

HOST = "127.0.0.1"
WEB_PORT = 5173
API_PORT = 8000
WEB = f"http://{HOST}:{WEB_PORT}"
FRONTEND = WORKSPACE / "frontend"
MARKER = WORKSPACE / ".runtime" / "local-server"


def frontend_check() -> str:
    node = shutil.which("node")
    if (
        not node
        or int(
            subprocess.check_output([node, "-p", 'process.versions.node.split(".")[0]'], text=True)
        )
        < 24
    ):
        raise SystemExit("请先安装 Node.js 24 或更高版本。")
    packages = ("vite/bin/vite.js", "playwright-core/package.json", "@milkdown/crepe/package.json")
    if any(not (FRONTEND / "node_modules" / package).exists() for package in packages):
        raise SystemExit("前端依赖尚未就绪，请在 frontend 目录执行 npm ci。")
    return node


def check() -> str:
    node = frontend_check()
    cfg = settings()
    ZoneInfo(cfg.study_timezone)
    check_database()
    if not (cfg.llm_api_key and cfg.llm_base_url and cfg.llm_model):
        print("未配置大模型，AI 生成与批改暂不可用。")
    if not shutil.which("soffice"):
        print("未找到 LibreOffice，Word 文档可使用原文预览。")
    for name, local in [
        ("bge-m3", not cfg.embedding_url),
        ("bge-reranker-v2-m3", cfg.rerank and not cfg.reranker_url),
    ]:
        if local and any(
            not (cfg.model_root / name / f).is_file() for f in ("model.onnx", "tokenizer.json")
        ):
            print(f"{name} 权重缺失，请运行 uv run python -m scripts.prepare_models。")
    return node


def require_free_ports():
    for port in (API_PORT, WEB_PORT):
        with socket.socket() as sock:
            if sys.platform == "win32":
                sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            try:
                sock.bind((HOST, port))
            except OSError as exc:
                raise SystemExit(f"端口 {port} 已被占用。请检查现有服务，未停止任何进程。") from exc


@contextmanager
def frontend(node: str):
    # Neither the Vite server nor the browser needs database or model credentials.
    allowed = {
        "PATH",
        "SYSTEMROOT",
        "SYSTEMDRIVE",
        "WINDIR",
        "COMSPEC",
        "PATHEXT",
        "HOME",
        "USERPROFILE",
        "LOCALAPPDATA",
        "APPDATA",
        "TEMP",
        "TMP",
        "TMPDIR",
        "LANG",
        "LC_ALL",
    }
    env = {k: v for k, v in os.environ.items() if k.upper() in allowed}
    env["API_ORIGIN"] = f"http://{HOST}:{API_PORT}"
    subprocess.run([node, "scripts/pdf-assets.mjs"], cwd=FRONTEND, env=env, check=True)
    process = subprocess.Popen(
        [
            node,
            "node_modules/vite/bin/vite.js",
            "--host",
            HOST,
            "--port",
            str(WEB_PORT),
            "--strictPort",
        ],
        cwd=FRONTEND,
        env=env,
        stdin=subprocess.DEVNULL,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    try:
        yield process
    finally:
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


def marker() -> str:
    try:
        return MARKER.read_text("ascii").strip()
    except FileNotFoundError:
        return ""


async def serve(node: str, open_browser: bool):
    require_free_ports()
    token = uuid4().hex
    server = uvicorn.Server(
        uvicorn.Config(
            "app.main:app", host=HOST, port=API_PORT, access_log=False, timeout_graceful_shutdown=15
        )
    )
    MARKER.parent.mkdir(exist_ok=True)
    with frontend(node) as vite:
        task = asyncio.create_task(server.serve())
        try:
            async with asyncio.timeout(90), httpx.AsyncClient(trust_env=False, timeout=3) as client:
                while True:
                    if task.done() or vite.poll() is not None:
                        raise SystemExit("服务启动失败，请检查上面的启动信息。")
                    if server.started:
                        try:
                            result = await client.get(WEB + "/api/health")
                            if (
                                result.is_success
                                and result.json().get("status") == "ok"
                                and (await client.get(WEB)).is_success
                            ):
                                break
                        except (httpx.HTTPError, ValueError):
                            pass
                    await asyncio.sleep(0.3)
            MARKER.write_text(token, encoding="ascii")
            print(f"知屿已就绪，打开 {WEB} 。按 Ctrl+C 或运行 stop.cmd 结束。", flush=True)
            if open_browser:
                await asyncio.to_thread(webbrowser.open, WEB)
            while marker() == token and not server.should_exit:
                if task.done() or vite.poll() is not None:
                    raise SystemExit("前端或后端已停止，正在关闭其余服务。")
                await asyncio.sleep(0.5)
        finally:
            server.should_exit = True
            if marker() == token:
                MARKER.unlink(missing_ok=True)
            await task


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--stop", action="store_true")
    group.add_argument("--check", action="store_true")
    parser.add_argument("--open", action="store_true")
    args = parser.parse_args()
    if args.stop:
        if marker():
            MARKER.unlink(missing_ok=True)
            print("已请求本项目启动器关闭服务。")
        else:
            print("未发现本项目启动器的运行标记。")
        return
    node = check()
    if args.check:
        print("前端依赖与数据库检查通过。")
        return
    asyncio.run(serve(node, args.open))


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
    except Exception as exc:
        raise SystemExit(
            f"启动失败（{type(exc).__name__}），请按 README 检查环境配置、数据库连接和前端依赖。"
        ) from None
