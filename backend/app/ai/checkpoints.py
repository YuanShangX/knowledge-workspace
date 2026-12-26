"""PostgresSaver offloaded for async graphs, including Windows Proactor loops."""

import asyncio
from contextlib import asynccontextmanager

from langgraph.checkpoint.postgres import PostgresSaver
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from app.core.config import get_settings


class GraphSaver(PostgresSaver):
    async def aget_tuple(self, *args, **kwargs):
        return await asyncio.to_thread(self.get_tuple, *args, **kwargs)

    async def aput(self, *args, **kwargs):
        return await asyncio.to_thread(self.put, *args, **kwargs)

    async def aput_writes(self, *args, **kwargs):
        return await asyncio.to_thread(self.put_writes, *args, **kwargs)

    async def adelete_thread(self, thread_id: str):
        await asyncio.to_thread(self.delete_thread, thread_id)

    async def alist(self, *args, **kwargs):
        rows = await asyncio.to_thread(lambda: list(self.list(*args, **kwargs)))
        for row in rows:
            yield row

    async def aget_delta_channel_history(self, *args, **kwargs):
        return await asyncio.to_thread(self.get_delta_channel_history, *args, **kwargs)


@asynccontextmanager
async def checkpoints():
    pool = ConnectionPool(
        get_settings().conninfo(),
        min_size=1,
        max_size=5,
        open=False,
        kwargs={"row_factory": dict_row, "autocommit": True, "prepare_threshold": 0},
    )
    try:
        await asyncio.to_thread(pool.open, wait=True)
        saver = GraphSaver(pool)
        await asyncio.to_thread(saver.setup)
        yield saver
    finally:
        await asyncio.to_thread(pool.close)
