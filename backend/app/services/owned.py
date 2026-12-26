"""Tenant-aware lookups shared by API routes and agent tools."""

from typing import TypeVar

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import User
from app.models.base import Owned

T = TypeVar("T", bound=Owned)


async def owned(
    db: AsyncSession, model: type[T], key: int, user_id: int, *, lock: bool = False
) -> T:
    query = select(model).where(model.user_id == user_id, model.id == key)
    if lock:
        query = query.with_for_update().execution_options(populate_existing=True)
    item = await db.scalar(query)
    if item is None:
        raise HTTPException(404, "记录不存在或已删除")
    return item


async def lock_library(db: AsyncSession, user_id: int):
    # Serialize changes that span multiple rows, including folder moves and disk cleanup.
    await db.scalar(select(User.id).where(User.id == user_id).with_for_update(key_share=True))
