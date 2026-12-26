"""Distinguish a removed search scope from a deliberate whole-library selection."""

import sqlalchemy as sa
from alembic import op

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "chat_sessions",
        sa.Column(
            "scope_limited",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
            comment="最近一次资料问答是否限定范围，原范围删除后仍保留此标记",
        ),
    )
    # Preserve the original conversation ordering during the backfill. Alembic holds
    # the table lock until the transaction commits or rolls back.
    op.execute("ALTER TABLE chat_sessions DISABLE TRIGGER update_timestamp")
    op.execute(
        "UPDATE chat_sessions SET scope_limited = true "
        "WHERE scope_folder_id IS NOT NULL OR scope_document_id IS NOT NULL"
    )
    op.execute("ALTER TABLE chat_sessions ENABLE TRIGGER update_timestamp")
    op.alter_column(
        "chat_sessions", "scope_document_id", comment="限定检索文档，范围失效时需用户重新选择"
    )


def downgrade():
    op.alter_column(
        "chat_sessions", "scope_document_id", comment="限定检索文档，两个范围均为空时查询全部资料"
    )
    op.drop_column("chat_sessions", "scope_limited")
