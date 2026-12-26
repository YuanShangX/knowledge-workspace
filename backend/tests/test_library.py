"""Database-only contracts for both hierarchies and the retrieval store."""

import pytest
from psycopg import errors, sql


@pytest.mark.parametrize("table", ["folders", "knowledge_points"])
def test_hierarchies_reject_cycles_and_cross_user_parents(db, users, table):
    alice, bob = users

    def node(user, parent, name):
        return db.execute(
            sql.SQL("INSERT INTO {}(user_id,parent_id,name) VALUES(%s,%s,%s) RETURNING id").format(
                sql.Identifier(table)
            ),
            (user, parent, name),
        ).fetchone()[0]

    top = node(alice, None, "课程")
    child = node(alice, top, "章节")
    leaf = node(alice, child, "小节")
    update = sql.SQL("UPDATE {} SET parent_id=%s WHERE id=%s").format(sql.Identifier(table))
    for target in (leaf, child, top):
        with pytest.raises(errors.CheckViolation), db.transaction():
            db.execute(update, (target, top))
    with pytest.raises(errors.ForeignKeyViolation), db.transaction():
        node(bob, top, "其他")
    node(bob, None, "课程")
    if table == "folders":
        with pytest.raises(errors.UniqueViolation), db.transaction():
            node(alice, None, "课程")


def make_doc(db, user, folder=None):
    return db.execute(
        """INSERT INTO documents(user_id,folder_id,file_name,file_type,file_size,storage_path)
      VALUES(%s,%s,'资料.pdf','pdf',23,'file.pdf') RETURNING id""",
        (user, folder),
    ).fetchone()[0]


def add_chunk(db, user, doc):
    db.execute(
        """INSERT INTO document_chunks(user_id,document_id,content,chunk_index,embedding)
      VALUES (%s,%s,'数据库原理 PostgreSQL',0,%s::vector)""",
        (user, doc, str([1] + [0] * 1023)),
    )


def test_document_moves_scope_and_cascades(db, users):
    user, other = users
    a, b = [
        db.execute(
            "INSERT INTO folders(user_id,name) VALUES (%s,%s) RETURNING id", (user, name)
        ).fetchone()[0]
        for name in ["甲", "乙"]
    ]
    doc = make_doc(db, user, a)
    with pytest.raises(errors.ForeignKeyViolation), db.transaction():
        make_doc(db, other, a)
    with pytest.raises(errors.ForeignKeyViolation), db.transaction():
        add_chunk(db, other, doc)
    add_chunk(db, user, doc)
    db.execute("INSERT INTO notes(user_id,title,document_id) VALUES(%s,'摘录',%s)", (user, doc))
    db.execute("INSERT INTO notes(user_id,title,folder_id) VALUES(%s,'本章笔记',%s)", (user, b))
    db.execute(
        "INSERT INTO pdf_highlights(user_id,document_id,page_no,selected_text) VALUES(%s,%s,1,'内容')",
        (user, doc),
    )
    db.execute(
        "INSERT INTO chat_sessions(user_id,title,thread_id,scope_document_id) VALUES(%s,'会话','chat:test',%s)",
        (user, doc),
    )
    for folder in (a, None, b):
        db.execute("UPDATE documents SET folder_id=%s WHERE id=%s", (folder, doc))
        assert db.execute(
            "SELECT folder_id FROM document_chunks WHERE document_id=%s", (doc,)
        ).fetchone() == (folder,)
    db.execute("DELETE FROM folders WHERE id=%s", (b,))
    assert db.execute("SELECT user_id,document_id FROM notes").fetchall() == [(user, None)]
    assert db.execute("SELECT user_id,scope_document_id FROM chat_sessions").fetchone() == (
        user,
        None,
    )
    for table in ("documents", "document_chunks", "pdf_highlights"):
        assert not db.execute(sql.SQL("SELECT 1 FROM {}").format(sql.Identifier(table))).fetchone()


def test_real_vector_and_full_text_indexes(db, users):
    user = users[0]
    doc = make_doc(db, user)
    add_chunk(db, user, doc)
    db.execute("SET LOCAL enable_seqscan=off")
    vector = "SELECT id FROM document_chunks ORDER BY embedding <=> %s::vector LIMIT 1"
    lexical = (
        "SELECT id FROM document_chunks WHERE tsv @@ phraseto_tsquery('simple',kw_search_text(%s))"
    )
    for statement, param, index in [
        (vector, str([1] + [0] * 1023), "idx_chunks_embedding_hnsw"),
        (lexical, "数据库", "idx_chunks_tsv_gin"),
        (lexical, "postgresql", "idx_chunks_tsv_gin"),
    ]:
        assert index in str(db.execute("EXPLAIN " + statement, (param,)).fetchall())
        assert db.execute(statement, (param,)).fetchone()
    assert not db.execute(lexical, ("数库",)).fetchone()
