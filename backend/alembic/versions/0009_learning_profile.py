"""Keep explicit response preferences and the latest evidence-based assessment per account."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "user_profiles", sa.Column("answer_detail", sa.String(16), comment="学生选定的讲解详略程度")
    )
    op.add_column(
        "user_profiles",
        sa.Column(
            "stage_report",
            JSONB(),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
            comment="最近一次阶段评价和生成依据",
        ),
    )
    op.create_check_constraint(
        "answer_detail", "user_profiles", "answer_detail IN ('简短','适中','详细')"
    )
    op.create_check_constraint(
        "stage_report_object", "user_profiles", "jsonb_typeof(stage_report) = 'object'"
    )


def downgrade():
    for name in ("answer_detail", "stage_report_object"):
        op.drop_constraint(op.f("ck_user_profiles_" + name), "user_profiles", type_="check")
    op.drop_column("user_profiles", "stage_report")
    op.drop_column("user_profiles", "answer_detail")
