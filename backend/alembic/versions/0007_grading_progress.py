"""Resume grading at the next page and preserve separate reference answers."""

import sqlalchemy as sa
from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "homework_submissions",
        sa.Column(
            "processed_pages",
            sa.Integer(),
            nullable=False,
            server_default="0",
            comment="已校验并保存的作业页数",
        ),
    )
    op.create_check_constraint("processed_pages", "homework_submissions", "processed_pages >= 0")
    op.add_column(
        "homework_grading_items", sa.Column("reference_answer", sa.Text(), comment="批改参考答案")
    )


def downgrade():
    op.drop_column("homework_grading_items", "reference_answer")
    op.drop_constraint(
        op.f("ck_homework_submissions_processed_pages"), "homework_submissions", type_="check"
    )
    op.drop_column("homework_submissions", "processed_pages")
