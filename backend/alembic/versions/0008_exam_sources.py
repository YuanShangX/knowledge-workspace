"""Distinguish admissions cohorts and keep separate official evidence for each cycle."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None


def upgrade():
    for table in ("exam_infos", "grad_school_infos"):
        op.add_column(table, sa.Column("checked_on", sa.Date(), comment="公告核对日期"))
    op.add_column(
        "exam_infos", sa.Column("cycle", sa.String(120), comment="考试年度、批次或适用地区")
    )
    op.add_column(
        "grad_school_infos", sa.Column("study_type", sa.String(80), comment="培养方式和招生类别")
    )
    op.add_column(
        "grad_school_infos", sa.Column("count_note", sa.String(255), comment="人数与分数统计口径")
    )
    op.add_column(
        "grad_school_infos",
        sa.Column(
            "official_links",
            JSONB(),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
            comment="招生目录与复试线等补充来源",
        ),
    )
    op.create_unique_constraint(
        "uq_grad_school_program",
        "grad_school_infos",
        ["school_name", "college_name", "major_code", "major_name", "year", "study_type"],
        postgresql_nulls_not_distinct=True,
    )


def downgrade():
    op.drop_constraint("uq_grad_school_program", "grad_school_infos", type_="unique")
    for field in ("study_type", "count_note", "official_links", "checked_on"):
        op.drop_column("grad_school_infos", field)
    op.drop_column("exam_infos", "cycle")
    op.drop_column("exam_infos", "checked_on")
