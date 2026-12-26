"""Single-process review progress. Only completed notes go into the library."""

import asyncio
import logging
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.ai.graphs.review import review
from app.rag.indexer import notify
from app.schemas.review import Review, ReviewJob

log = logging.getLogger(__name__)


class ReviewJobs:
    def __init__(self, factory: async_sessionmaker):
        self.factory = factory
        self.jobs: dict[int, ReviewJob] = {}
        self.tasks: dict[int, asyncio.Task] = {}
        self.expirations: dict[int, asyncio.TimerHandle] = {}

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        for uid, task in self.tasks.items():
            if self.jobs[uid].status == "running" and not task.cancelling():
                task.cancel()
        await asyncio.gather(*self.tasks.values(), return_exceptions=True)
        for handle in self.expirations.values():
            handle.cancel()
        self.jobs.clear()
        self.tasks.clear()
        self.expirations.clear()

    def current(self, uid: int) -> ReviewJob | None:
        return self.jobs.get(uid)

    def start(self, uid: int, data: Review) -> ReviewJob:
        # Reservation and task creation run on the same event loop without an await.
        if uid in self.tasks and not self.tasks[uid].done():
            raise HTTPException(409, "已有复习资料正在整理，请先查看生成进度")
        self.forget(uid)
        job = self.jobs[uid] = ReviewJob(title=data.title)
        task = self.tasks[uid] = asyncio.create_task(self.run(uid, data, job))
        task.add_done_callback(lambda done: self.retire(uid, done))
        return job

    def forget(self, uid: int):
        if handle := self.expirations.pop(uid, None):
            handle.cancel()
        self.jobs.pop(uid, None)

    def retire(self, uid: int, task: asyncio.Task):
        if self.tasks.get(uid) is not task:
            return
        self.tasks.pop(uid)
        if task.cancelled():
            job = self.jobs[uid]
            job.status = "cancelled"
            job.message = "已停止整理，未生成新笔记"
        # Do not retain titles or failures indefinitely after a user leaves.
        self.expirations[uid] = asyncio.get_running_loop().call_later(3600, self.forget, uid)

    async def cancel(self, uid: int, key: UUID) -> ReviewJob:
        job = self.current(uid)
        if not job or job.id != key:
            raise HTTPException(404, "未找到本次整理任务")
        if job.status != "running":
            raise HTTPException(409, "任务已进入保存阶段或已结束，请刷新查看结果")
        task = self.tasks[uid]
        # A second tab can request cancellation while the DB session is closing.
        if not task.cancelling():
            task.cancel()
        await asyncio.wait([task])
        return job

    async def run(self, uid: int, data: Review, job: ReviewJob):
        try:
            async with self.factory() as db:
                note = await review(db, uid, data, job=job)
                job.note_id = note.id
                job.title = note.title
                job.status = "completed"
                job.message = "已保存到资料库"
            await notify()
        except HTTPException as exc:
            job.status = "failed"
            job.message = str(exc.detail)
        except Exception as exc:
            log.warning("Review failed (%s)", type(exc).__name__)
            job.status = "failed"
            job.message = "整理失败，请核对资料和模型服务后重试"
