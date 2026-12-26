import pytest
from fastapi import HTTPException

from app.services.sources import evidence


def hit(key, text, heading=None, *, ranked=False):
    value = {
        "document_id": key,
        "file_name": f"讲义{key}.pdf",
        "heading": heading,
        "page_no": key + 1,
        "snippet": text,
    }
    if ranked:
        value["rrf_score"] = 0.03
    return value


def test_short_material_is_preserved_even_with_many_small_documents():
    hits = [hit(i, f"片段{i}") for i in range(1, 31)]
    text, ids = evidence(hits, 1200, numbered=True)
    assert len(ids) == len(hits) and len(text) <= 1200
    for key in ids:
        assert f"文档编号 {key} 《讲义{key}.pdf 第 {key + 1} 页》 \n片段{key}" in text
    assert "…" not in text


def test_later_documents_and_ranked_hits_survive_with_long_sections():
    hits = [hit(3, "最相关的段落" * 120, ranked=True)]
    hits.extend(hit(k, f"课程{k}的第一节" + "长" * 3000) for k in (1, 2, 4, 5))
    hits.extend([hit(2, "课程2的第二节"), hit(6, "最后一章")])
    text, ids = evidence(hits, 1800)
    assert ids == {1, 2, 3, 4, 5, 6}
    assert text.startswith("《讲义3.pdf 第 4 页》") and text.endswith("最后一章")
    assert "最相关的段落" in text and "课程5的第一节" in text and len(text) <= 1800
    assert text.count("…") == 5


def test_large_scope_samples_across_ids_and_always_includes_ranked_docs():
    hits = [hit(42, "相关知识", ranked=True), hit(64, "重点", ranked=True)]
    hits.extend(hit(i, "主体内容" * 500) for i in range(1, 501))
    text, ids = evidence(hits, 15000, numbered=True)
    assert 5 < len(ids) < 500 and len(text) <= 15000
    assert {1, 42, 64, 500}.issubset(ids)
    assert any(210 < i < 290 for i in ids)
    for key in range(1, 501):
        assert (f"文档编号 {key} 《讲义{key}.pdf" in text) == (key in ids)
    assert evidence(hits, 15000, numbered=True) == (text, ids)


def test_title_cannot_consume_the_whole_budget_or_leave_dangling_citations():
    text, ids = evidence([hit(1, "正文", "长标题" * 5000), hit(2, "教材")], 450)
    assert ids == {1, 2} and "正文" in text and "教材" in text
    with pytest.raises(HTTPException) as no_text:
        evidence([], 1000)
    assert no_text.value.status_code == 422
    with pytest.raises(HTTPException):
        evidence([hit(9, "简答")], 5)
