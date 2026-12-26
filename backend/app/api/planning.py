from typing import Annotated

from fastapi import APIRouter, Query

from app.ai.graphs import plan_graph
from app.api.deps import DB, Current
from app.schemas.planning import BuildPlan, EditTask, NewTask, StartFocus, TaskFilter
from app.services import focus, plans, tasks

router = APIRouter(tags=["计划、待办与番茄钟"])


@router.get("/tasks")
async def list_tasks(db: DB, user: Current, filters: Annotated[TaskFilter, Query()]):
    return await tasks.listing(db, user.id, filters)


@router.post("/tasks", status_code=201)
async def create_task(db: DB, user: Current, data: NewTask):
    return await tasks.create(db, user.id, data)


@router.patch("/tasks/{key}")
async def edit_task(db: DB, user: Current, key: int, data: EditTask):
    return await tasks.edit(db, user.id, key, data)


@router.delete("/tasks/{key}", status_code=204)
async def remove_task(db: DB, user: Current, key: int):
    await tasks.remove(db, user.id, key)


@router.get("/focus")
async def current_timer(db: DB, user: Current):
    return await focus.status(db, user.id)


@router.get("/focus/record")
async def records(db: DB, user: Current):
    return await focus.record(db, user.id)


@router.post("/focus", status_code=201)
async def start_timer(db: DB, user: Current, data: StartFocus):
    return await focus.start(db, user.id, data)


@router.post("/focus/{key}/stop")
async def stop_timer(db: DB, user: Current, key: int):
    return await focus.stop(db, user.id, key)


@router.get("/plans")
async def list_plans(db: DB, user: Current):
    return await plans.listing(db, user.id)


@router.post("/plans", status_code=201)
async def create_plan(db: DB, user: Current, data: BuildPlan):
    return await plan_graph.generate(db, user.id, data)


@router.get("/plans/{key}")
async def detail(db: DB, user: Current, key: int):
    return await plans.detail(db, user.id, key)


@router.post("/plans/{key}/archive")
async def archive(db: DB, user: Current, key: int):
    return await plans.change_status(db, user.id, key)
