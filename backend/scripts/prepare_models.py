"""Fetch pinned ONNX weights for local dense retrieval and reranking, verifying each file."""

import hashlib
import time
from pathlib import Path

import httpx

from app.core.settings import settings

ARTIFACTS = {
    "bge-m3": (
        "onnx-community/bge-m3-ONNX",
        "25b9af8e87a38eb120cfe87125383677b9cd309e",
        "2237f770aad5c71bbc1fc2d361a57f9a37400574cc9eff32626f0cdb49234730",
        "249df0778f236f6ece390de0de746838ef25b9d6954b68c2ee71249e0a9d8fd4",
    ),
    "bge-reranker-v2-m3": (
        "tss-deposium/bge-reranker-v2-m3-onnx-int8",
        "fe43c1d36fd1c0f90f9296c053f11a950d4f833a",
        "dd1b7800bdfde4afd4aab79ea75752250e11fa043ddc397cbf8e8a1c9a809b44",
        "8bf8afbfd11306bd872018c53bfdf2e160a56f8edbcf49933324404791c148d3",
    ),
}


def verified(path: Path, digest: str) -> bool:
    if not path.is_file():
        return False
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest() == digest


def download(url: str, path: Path, digest: str):
    if verified(path, digest):
        return
    partial = path.with_suffix(".part")
    for attempt in range(5):
        try:
            offset = partial.stat().st_size if partial.exists() else 0
            with httpx.stream(
                "GET",
                url,
                headers={"Range": f"bytes={offset}-"} if offset else {},
                timeout=80,
                follow_redirects=True,
            ) as r:
                if r.status_code == 416:
                    if verified(partial, digest):
                        partial.replace(path)
                        return
                    partial.unlink(missing_ok=True)
                    continue
                r.raise_for_status()
                with partial.open("ab" if r.status_code == 206 and offset else "wb") as out:
                    for chunk in r.iter_bytes(1024 * 256):
                        out.write(chunk)
            if not verified(partial, digest):
                partial.unlink(missing_ok=True)
                raise ValueError("模型文件校验未通过")
            partial.replace(path)
            print(path.name, "已校验", flush=True)
            return
        except (httpx.HTTPError, ValueError) as e:
            print(
                path.name,
                type(e).__name__,
                getattr(getattr(e, "response", None), "status_code", None),
                flush=True,
            )
            time.sleep(2**attempt)
    raise SystemExit(f"无法下载 {path.name}，请检查网络后重试")


if __name__ == "__main__":
    root = settings().model_root
    for name, (repo, rev, weight, tokenizer) in ARTIFACTS.items():
        directory = root / name
        directory.mkdir(exist_ok=True, parents=True)
        print(name, flush=True)
        base = f"https://huggingface.co/{repo}/resolve/{rev}/"
        download(base + "tokenizer.json", directory / "tokenizer.json", tokenizer)
        download(base + "onnx/model_int8.onnx", directory / "model.onnx", weight)
