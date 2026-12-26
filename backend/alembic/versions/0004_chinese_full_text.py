"""Preserve Han character positions for Chinese phrases in PostgreSQL full-text search."""

from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def _recompute_tsv(expression: str) -> None:
    # PostgreSQL 16 cannot replace a generated expression in place. Only the derived
    # column and its GIN index are rebuilt. Source text, metadata and vectors stay intact.
    op.drop_index("idx_chunks_tsv_gin", table_name="document_chunks")
    op.drop_column("document_chunks", "tsv")
    op.execute(f"""
        ALTER TABLE document_chunks ADD COLUMN tsv tsvector
        GENERATED ALWAYS AS (to_tsvector('simple', {expression})) STORED NOT NULL
    """)
    op.create_index("idx_chunks_tsv_gin", "document_chunks", ["tsv"], postgresql_using="gin")
    op.alter_column("document_chunks", "tsv", comment="标题和正文自动生成的全文检索列")


def upgrade() -> None:
    op.execute(r"""
        CREATE FUNCTION kw_search_text(input_text text) RETURNS text
        LANGUAGE sql IMMUTABLE STRICT PARALLEL SAFE AS $$
            SELECT regexp_replace(input_text COLLATE "C", '([㐀-䶿一-鿿])', ' \1 ', 'g')
        $$
    """)
    op.execute(r"""
        CREATE FUNCTION kw_search_query(input_text text) RETURNS tsquery
        LANGUAGE plpgsql IMMUTABLE STRICT PARALLEL SAFE AS $$
        DECLARE
            term text;
            part tsquery;
            result tsquery;
        BEGIN
            IF input_text COLLATE "C" !~ '[㐀-䶿一-鿿]' THEN
                RETURN plainto_tsquery('simple', input_text);
            END IF;
            -- Match a Chinese term as an ordered phrase. Combine distinct terms with AND.
            FOREACH term IN ARRAY regexp_split_to_array(btrim(input_text), '\s+') LOOP
                part := phraseto_tsquery('simple', kw_search_text(term));
                IF numnode(part) > 0 THEN
                    result := CASE WHEN result IS NULL THEN part ELSE result && part END;
                END IF;
            END LOOP;
            RETURN result;
        END;
        $$
    """)
    _recompute_tsv("kw_search_text(coalesce(heading, '') || ' ' || content)")


def downgrade() -> None:
    _recompute_tsv("coalesce(heading, '') || ' ' || content")
    op.execute("DROP FUNCTION kw_search_query(text)")
    op.execute("DROP FUNCTION kw_search_text(text)")
