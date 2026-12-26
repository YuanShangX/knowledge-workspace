from pathlib import Path

from sqlalchemy import text

SQL = text(
    (Path(__file__).resolve().parents[1] / "sql" / "hybrid_search.sql").read_text(encoding="utf-8")
)


def test_hybrid_search_scope_ranking_and_index_toggle(migrations):
    conn = migrations.attributes["connection"]
    assert conn.engine.url.database.startswith("kw_test_")
    vector = str([1] + [0] * 1023)
    other = str([0, 1] + [0] * 1022)
    with conn.begin_nested() as tx:
        alice, bob = conn.execute(
            text(
                "INSERT INTO users(username,password_hash) VALUES('alice','test'),('bob','test') RETURNING id"
            )
        ).scalars()
        root = conn.execute(
            text("INSERT INTO folders(user_id,name) VALUES (:u,'计算机') RETURNING id"),
            {"u": alice},
        ).scalar_one()
        child = conn.execute(
            text(
                "INSERT INTO folders(user_id,name,parent_id) VALUES (:u,'操作系统',:f) RETURNING id"
            ),
            {"u": alice, "f": root},
        ).scalar_one()

        def add_doc(user, folder, title, contents, embedding, status="ready"):
            doc = conn.execute(
                text("""
                INSERT INTO documents(user_id,folder_id,file_name,file_type,file_size,storage_path,parse_status)
                VALUES (:u,:f,:title,'pdf',50,'test.pdf',:status) RETURNING id
            """),
                {"u": user, "f": folder, "title": title, "status": status},
            ).scalar_one()
            conn.execute(
                text("""
                INSERT INTO document_chunks(user_id,document_id,chunk_index,embedding,content,page_no)
                VALUES (:u,:doc,0,CAST(:v AS vector),:contents,18)
            """),
                {"u": user, "doc": doc, "v": embedding, "contents": contents},
            )
            return doc

        def search(folder=None, document=None, documents=None):
            return (
                conn.execute(
                    SQL,
                    {
                        "user_id": alice,
                        "query_text": "死锁",
                        "query_embedding": vector,
                        "folder_id": folder,
                        "document_id": document,
                        "document_ids": documents,
                    },
                )
                .mappings()
                .all()
            )

        # 关键词命中的资料向量距离更远，融合后应该排到首位。
        matched = add_doc(alice, child, "教材.pdf", "计算机操作系统中的死锁条件", other)
        unrelated = add_doc(alice, None, "习题.pdf", "锁死和死记硬背锁", vector)
        hidden = add_doc(bob, None, "他人资料.pdf", "死锁", vector)
        add_doc(alice, child, "未完成.pdf", "死锁", vector, "indexing")
        rows = search()
        assert [row["document_id"] for row in rows] == [matched, unrelated]
        assert rows[0]["file_name"] == "教材.pdf" and rows[0]["page_no"] == 18
        assert [row["document_id"] for row in search(folder=root)] == [matched]
        assert [row["document_id"] for row in search(document=unrelated)] == [unrelated]
        assert search(document=hidden) == []
        assert [row["document_id"] for row in search(documents=[hidden, unrelated])] == [unrelated]
        assert search(documents=[]) == []
        conn.execute(text("UPDATE documents SET is_indexed=false WHERE id=:doc"), {"doc": matched})
        assert search(folder=root) == []
        assert [row["document_id"] for row in search()] == [unrelated]
        tx.rollback()
    conn.rollback()
