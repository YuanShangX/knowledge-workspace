import pytest

from app.core.settings import settings
from app.rag import embedder


def test_ordered_results_fail_closed_on_damaged_or_ambiguous_batch():
    rows = [{"index": 1, "result": "第二段"}, {"index": 0, "result": "第一段"}]
    assert embedder.ordered_results(rows, 2, "向量服务") == rows[::-1]
    for broken in (
        None,
        {},
        rows[:1],
        [rows[1], rows[1]],
        [{}, rows[0]],
        [{"index": -1}, rows[0]],
        [{"index": 2}, rows[0]],
        [{"index": False}, rows[0]],
    ):
        with pytest.raises(RuntimeError, match="序号"):
            embedder.ordered_results(broken, 2, "向量服务")


@pytest.mark.asyncio
async def test_api_batch_results_always_follow_source_order(monkeypatch):
    cfg = settings()
    monkeypatch.setattr(cfg, "embedding_url", "https://example.invalid/embeddings")
    monkeypatch.setattr(cfg, "reranker_url", "https://example.invalid/rerank")
    a, b = [1.0] + [0.0] * 1023, [0.0] * 1023 + [1.0]
    examples = ["材料甲", "材料乙"]

    async def response(url, data):
        if url == cfg.embedding_url:
            assert data["input"] == examples
            return {"data": [{"index": 1, "embedding": b}, {"index": 0, "embedding": a}]}
        assert data["documents"] == examples
        return {
            "results": [{"index": 1, "relevance_score": 0.9}, {"index": 0, "relevance_score": 0.2}]
        }

    monkeypatch.setattr(embedder, "request", response)
    assert await embedder.embed(examples) == [a, b]
    assert await embedder.rerank("材料乙", examples) == [0.2, 0.9]
    assert await embedder.rerank("空集合", []) == []


@pytest.mark.asyncio
async def test_bad_vector_and_nonfinite_scores_are_not_used(monkeypatch):
    cfg = settings()
    monkeypatch.setattr(cfg, "embedding_url", "https://example.invalid/embeddings")
    monkeypatch.setattr(cfg, "reranker_url", "https://example.invalid/rerank")

    async def response(url, data):
        if url == cfg.embedding_url:
            return {"data": [{"index": 0, "embedding": [0.0] * 1024}]}
        return {"results": [{"index": 0, "relevance_score": float("nan")}]}

    monkeypatch.setattr(embedder, "request", response)
    with pytest.raises(RuntimeError, match="1024"):
        await embedder.embed(["资料"])
    with pytest.raises(RuntimeError, match="重排"):
        await embedder.rerank("资料", ["正文"])
