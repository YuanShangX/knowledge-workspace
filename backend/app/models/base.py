"""Shared column and ownership rules for the 22 business tables."""

from datetime import datetime

from sqlalchemy import (
    BigInteger,
    DateTime,
    FetchedValue,
    ForeignKey,
    ForeignKeyConstraint,
    MetaData,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    metadata = MetaData(
        naming_convention={
            "pk": "pk_%(table_name)s",
            "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
            "ck": "ck_%(table_name)s_%(constraint_name)s",
            "uq": "uq_%(table_name)s_%(column_0_N_name)s",
            "ix": "ix_%(table_name)s_%(column_0_N_name)s",
        }
    )
    type_annotation_map = {datetime: DateTime(timezone=True)}


class HasId:
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, comment="记录主键")


class Owned:
    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="CASCADE"), comment="所属用户"
    )


class Created:
    created_at: Mapped[datetime] = mapped_column(server_default=func.now(), comment="创建时间")


class Updated:
    updated_at: Mapped[datetime] = mapped_column(
        server_default=func.now(), server_onupdate=FetchedValue(), comment="最近更新时间"
    )


def owned_fk(column: str, target: str, *, cascade: bool = False) -> ForeignKeyConstraint:
    """A reference can never join records from different users.

    For optional links only clear the reference on delete, preserving the owning user.
    """
    return ForeignKeyConstraint(
        [column, "user_id"],
        [f"{target}.id", f"{target}.user_id"],
        ondelete="CASCADE" if cascade else f"SET NULL ({column})",
    )


def json_array(comment: str):
    return mapped_column(JSONB, comment=comment, server_default=text("'[]'::jsonb"))


def json_object(comment: str):
    return mapped_column(JSONB, comment=comment, server_default=text("'{}'::jsonb"))
