"""Add the task creation time and preserve the original school subject description."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "study_tasks",
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
            comment="创建时间",
        ),
    )
    op.alter_column("grad_school_infos", "exam_subjects", server_default=None, nullable=True)
    op.alter_column(
        "grad_school_infos",
        "exam_subjects",
        type_=sa.Text(),
        existing_type=JSONB(),
        postgresql_using="NULLIF(exam_subjects, '[]'::jsonb)::text",
        comment="院校公布的考试科目及选考要求",
    )


def downgrade() -> None:
    op.alter_column(
        "grad_school_infos",
        "exam_subjects",
        type_=JSONB(),
        existing_type=sa.Text(),
        postgresql_using="CASE WHEN exam_subjects IS NULL THEN '[]'::jsonb "
        "WHEN exam_subjects IS JSON ARRAY THEN exam_subjects::jsonb "
        "ELSE jsonb_build_array(exam_subjects) END",
        comment="考试科目列表",
    )
    op.alter_column(
        "grad_school_infos", "exam_subjects", server_default=sa.text("'[]'::jsonb"), nullable=False
    )
    op.drop_column("study_tasks", "created_at")
