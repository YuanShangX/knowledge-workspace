"""Protect both trees, keep chunk scopes synchronized and update timestamps."""

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

UPDATED_TABLES = (
    "user_profiles",
    "documents",
    "notes",
    "chat_sessions",
    "exam_infos",
    "grad_school_infos",
)
TREES = ("folders", "knowledge_points")


def upgrade() -> None:
    op.execute("""
        CREATE FUNCTION touch_updated_at() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            NEW.updated_at := clock_timestamp();
            RETURN NEW;
        END;
        $$
    """)
    for table in UPDATED_TABLES:
        op.execute(f"""
            CREATE TRIGGER update_timestamp BEFORE UPDATE ON {table}
            FOR EACH ROW EXECUTE FUNCTION touch_updated_at()
        """)

    for table in TREES:
        # Serialize concurrent moves for the same user. AFTER also sees multi-row changes.
        op.execute(f"""
            CREATE FUNCTION check_{table}_tree() RETURNS trigger LANGUAGE plpgsql AS $$
            BEGIN
                PERFORM 1 FROM users WHERE id = NEW.user_id FOR NO KEY UPDATE;
                IF EXISTS (
                    WITH RECURSIVE ancestors AS (
                        SELECT id, parent_id FROM {table}
                        WHERE id = NEW.parent_id AND user_id = NEW.user_id
                        UNION
                        SELECT p.id, p.parent_id FROM {table} p
                        JOIN ancestors a ON p.id = a.parent_id
                        WHERE p.user_id = NEW.user_id
                    ) SELECT 1 FROM ancestors WHERE id = NEW.id
                ) THEN
                    RAISE EXCEPTION '{table} hierarchy cannot contain a cycle'
                        USING ERRCODE = '23514', CONSTRAINT = 'ck_{table}_acyclic';
                END IF;
                RETURN NULL;
            END;
            $$
        """)
        op.execute(f"""
            CREATE TRIGGER reject_cycle AFTER INSERT OR UPDATE OF parent_id, user_id ON {table}
            FOR EACH ROW WHEN (NEW.parent_id IS NOT NULL)
            EXECUTE FUNCTION check_{table}_tree()
        """)

    # The document is the authoritative source for its chunks' denormalized folder_id.
    op.execute("""
        CREATE FUNCTION derive_chunk_folder() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            SELECT folder_id INTO NEW.folder_id FROM documents
            WHERE id = NEW.document_id AND user_id = NEW.user_id FOR SHARE;
            RETURN NEW;
        END;
        $$
    """)
    op.execute("""
        CREATE TRIGGER set_chunk_folder
        BEFORE INSERT OR UPDATE OF document_id, user_id, folder_id ON document_chunks
        FOR EACH ROW EXECUTE FUNCTION derive_chunk_folder()
    """)
    op.execute("""
        CREATE FUNCTION move_document_chunks() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            UPDATE document_chunks SET folder_id = NEW.folder_id
            WHERE document_id = NEW.id AND user_id = NEW.user_id;
            RETURN NULL;
        END;
        $$
    """)
    op.execute("""
        CREATE TRIGGER sync_chunk_folder AFTER UPDATE OF folder_id ON documents
        FOR EACH ROW WHEN (OLD.folder_id IS DISTINCT FROM NEW.folder_id)
        EXECUTE FUNCTION move_document_chunks()
    """)
    op.execute("""
        UPDATE document_chunks c SET folder_id = d.folder_id FROM documents d
        WHERE c.document_id = d.id AND c.folder_id IS DISTINCT FROM d.folder_id
    """)


def downgrade() -> None:
    op.execute("DROP TRIGGER sync_chunk_folder ON documents")
    op.execute("DROP FUNCTION move_document_chunks()")
    op.execute("DROP TRIGGER set_chunk_folder ON document_chunks")
    op.execute("DROP FUNCTION derive_chunk_folder()")
    for table in TREES:
        op.execute(f"DROP TRIGGER reject_cycle ON {table}")
        op.execute(f"DROP FUNCTION check_{table}_tree()")
    for table in UPDATED_TABLES:
        op.execute(f"DROP TRIGGER update_timestamp ON {table}")
    op.execute("DROP FUNCTION touch_updated_at()")
