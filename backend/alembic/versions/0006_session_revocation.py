"""Allow password changes and sign-out to invalidate issued JWTs immediately."""

import sqlalchemy as sa
from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "users",
        sa.Column(
            "auth_version",
            sa.BigInteger(),
            nullable=False,
            server_default="0",
            comment="登录凭证版本，改密或退出时递增",
        ),
    )


def downgrade():
    op.drop_column("users", "auth_version")
