"""Request-scoped database access for the FastAPI service layer."""

from collections.abc import AsyncIterator
from functools import lru_cache

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import DatabaseSettings, get_settings


def create_engine(settings: DatabaseSettings) -> AsyncEngine:
    return create_async_engine(
        settings.url(asynchronous=True), pool_pre_ping=True, hide_parameters=True
    )


@lru_cache
def session_factory() -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(create_engine(get_settings()), expire_on_commit=False)


async def get_session() -> AsyncIterator[AsyncSession]:
    """The caller commits deliberately. Closing rolls back any unfinished work."""
    async with session_factory()() as session:
        yield session


async def close_sessions() -> None:
    if session_factory.cache_info().currsize:
        await session_factory().kw["bind"].dispose()
        session_factory.cache_clear()
