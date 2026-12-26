-- SQLAlchemy text() 命名参数。query_embedding 为向量文本（[0.1,...]）。
-- user_id 来自登录身份。folder_id、document_id、document_ids 都为空时查该用户全部可检索资料。
-- 两路各召回 20 条，在数据库内 RRF 去重，供上层模型重排并挑选引用。
WITH RECURSIVE folder_scope(id) AS (
    SELECT id FROM folders WHERE user_id = :user_id AND id = CAST(:folder_id AS bigint)
    UNION ALL
    SELECT f.id FROM folders AS f JOIN folder_scope AS scope ON f.parent_id = scope.id
    WHERE f.user_id = :user_id
), eligible AS NOT MATERIALIZED (
    SELECT c.id, c.tsv, c.embedding
    FROM document_chunks AS c
    JOIN documents AS d ON d.id = c.document_id AND d.user_id = c.user_id
    WHERE c.user_id = :user_id AND d.is_indexed AND d.parse_status = 'ready'
      AND (CAST(:folder_id AS bigint) IS NULL OR c.folder_id IN (SELECT id FROM folder_scope))
      AND (CAST(:document_id AS bigint) IS NULL OR c.document_id = CAST(:document_id AS bigint))
      AND (CAST(:document_ids AS bigint[]) IS NULL OR c.document_id = ANY(CAST(:document_ids AS bigint[])))
), semantic AS (
    SELECT id, embedding <=> CAST(:query_embedding AS vector(1024)) AS distance
    FROM eligible
    ORDER BY distance
    LIMIT 20
), lexical AS (
    SELECT id, ts_rank_cd(tsv, kw_search_query(:query_text)) AS relevance
    FROM eligible
    WHERE tsv @@ kw_search_query(:query_text)
    ORDER BY relevance DESC, id
    LIMIT 20
), ranked AS (
    SELECT id, row_number() OVER (ORDER BY distance, id) AS position FROM semantic
    UNION ALL
    SELECT id, row_number() OVER (ORDER BY relevance DESC, id) AS position FROM lexical
), fused AS (
    SELECT id, sum(1.0 / (60 + position)) AS rrf_score FROM ranked GROUP BY id
)
SELECT c.id AS chunk_id, c.document_id, d.file_name, c.page_no, c.heading,
       c.content AS snippet, fused.rrf_score
FROM fused
JOIN document_chunks AS c ON c.id = fused.id
JOIN documents AS d ON d.id = c.document_id
ORDER BY fused.rrf_score DESC, c.id;
