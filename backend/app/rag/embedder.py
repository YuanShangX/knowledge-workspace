"""BGE dense and cross-encoder inference. No synthetic vectors or silent fallback."""

import asyncio
import threading
from functools import lru_cache

import httpx
import numpy as np

from app.core.settings import settings

_guard = threading.Lock()


@lru_cache(maxsize=2)
def _model(name: str):
    import onnxruntime as ort
    from tokenizers import Tokenizer

    cfg = settings()
    folder = cfg.model_root / name
    if not (folder / "model.onnx").is_file() or not (folder / "tokenizer.json").is_file():
        raise RuntimeError("本地检索模型缺失，请运行 python -m scripts.prepare_models")
    tokenizer = Tokenizer.from_file(str(folder / "tokenizer.json"))
    tokenizer.enable_truncation(max_length=768)
    tokenizer.enable_padding(pad_id=tokenizer.token_to_id("<pad>") or 1, pad_token="<pad>")
    options = ort.SessionOptions()
    options.intra_op_num_threads = cfg.inference_threads
    options.inter_op_num_threads = 1
    options.add_session_config_entry("session.intra_op.allow_spinning", "0")
    options.enable_cpu_mem_arena = False
    options.enable_mem_pattern = False
    sess = ort.InferenceSession(
        str(folder / "model.onnx"), sess_options=options, providers=["CPUExecutionProvider"]
    )
    return tokenizer, sess


def local_infer(inputs: list[str] | list[tuple[str, str]], rank: bool = False):
    with _guard:
        tokenizer, sess = _model("bge-reranker-v2-m3" if rank else "bge-m3")
        encoded = tokenizer.encode_batch(inputs)
        out = sess.run(
            None,
            {
                "input_ids": np.asarray([e.ids for e in encoded], dtype=np.int64),
                "attention_mask": np.asarray([e.attention_mask for e in encoded], dtype=np.int64),
            },
        )[0]
        if rank:
            return out[:, 0].tolist()
        cls = out[:, 0, :]
        return (cls / np.maximum(np.linalg.norm(cls, axis=1, keepdims=True), 1e-12)).tolist()


async def request(url: str, data: dict):
    cfg = settings()
    headers = (
        {"Authorization": "Bearer " + cfg.embedding_api_key.get_secret_value()}
        if cfg.embedding_api_key
        else {}
    )
    async with httpx.AsyncClient(timeout=cfg.llm_timeout, trust_env=False) as client:
        response = await client.post(url, json=data, headers=headers)
        response.raise_for_status()
        return response.json()


def ordered_results(rows: list[dict], count: int, service: str) -> list[dict]:
    """Require a one-to-one mapping before associating vectors or scores with sources."""
    if (
        not isinstance(rows, list)
        or len(rows) != count
        or any(not isinstance(d, dict) or type(d.get("index")) is not int for d in rows)
        or {d["index"] for d in rows} != set(range(count))
    ):
        raise RuntimeError(service + "返回的序号重复、缺失或无效")
    return sorted(rows, key=lambda item: item["index"])


async def embed(texts: list[str]) -> list[list[float]]:
    cfg = settings()
    if not texts:
        return []
    if cfg.embedding_url:
        out = await request(cfg.embedding_url, {"model": cfg.embedding_model, "input": texts})
        vectors = [d["embedding"] for d in ordered_results(out.get("data"), len(texts), "向量服务")]
    else:
        vectors = await asyncio.to_thread(local_infer, texts)
    matrix = np.asarray(vectors, dtype=np.float32)
    if (
        matrix.shape != (len(texts), 1024)
        or not np.isfinite(matrix).all()
        or not np.all(np.linalg.norm(matrix, axis=1) > 0)
    ):
        raise RuntimeError("向量服务应返回有效的 1024 维向量")
    return vectors


async def rerank(query: str, documents: list[str]) -> list[float]:
    cfg = settings()
    if not documents:
        return []
    if cfg.reranker_url:
        data = await request(
            cfg.reranker_url,
            {
                "model": cfg.reranker_model,
                "query": query,
                "documents": documents,
                "top_n": len(documents),
            },
        )
        scores = [
            float(d["relevance_score"])
            for d in ordered_results(data.get("results"), len(documents), "重排服务")
        ]
    else:
        scores = []
        for i in range(0, len(documents), 4):
            scores.extend(
                await asyncio.to_thread(
                    local_infer, [(query[:500], text) for text in documents[i : i + 4]], True
                )
            )
    if len(scores) != len(documents) or not np.isfinite(scores).all():
        raise RuntimeError("重排服务未返回完整有效的相关性分数")
    return scores
