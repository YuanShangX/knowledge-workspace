from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, OperationalError

from app.ai.checkpoints import checkpoints
from app.api import (
    auth,
    chat,
    exams,
    grading,
    knowledge,
    learning,
    library,
    notes,
    planning,
    practice,
    reviews,
    search,
)
from app.api.deps import DB
from app.core.session import close_sessions, session_factory
from app.core.settings import settings
from app.rag.indexer import indexing
from app.services.grading_queue import grading_worker
from app.services.review_jobs import ReviewJobs
from app.services.timer_worker import timers


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings().storage_root.mkdir(parents=True, exist_ok=True)
    try:
        async with (
            indexing(),
            checkpoints() as saver,
            grading_worker(saver),
            timers(),
            ReviewJobs(session_factory()) as jobs,
        ):
            app.state.checkpoints = saver
            app.state.review_jobs = jobs
            yield
    finally:
        await close_sessions()


app = FastAPI(
    title="知屿 · 学习工作台",
    version="0.1.0",
    lifespan=lifespan,
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",
    redoc_url=None,
)
api = APIRouter(prefix="/api")


@app.middleware("http")
async def safe_responses(request: Request, call_next):
    # The Vite proxy and production reverse proxy share the same origin. No cross-origin writes.
    if request.method not in {"GET", "HEAD", "OPTIONS"} and (
        request.headers.get("sec-fetch-site") == "cross-site"
        or request.headers.get("x-requested-with") != "KnowledgeWorkspace"
    ):
        return JSONResponse({"detail": "请从工作台提交请求"}, status_code=403)
    response = await call_next(request)
    response.headers.setdefault("Cache-Control", "private, no-store")
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("Referrer-Policy", "same-origin")
    return response


@app.exception_handler(RequestValidationError)
async def invalid_input(request: Request, exc: RequestValidationError):
    error = exc.errors()[0]
    msg = error.get("msg", "").removeprefix("Value error, ")
    hint = msg if any("一" <= c <= "鿿" for c in msg) else "输入有误，请检查必填项、格式和长度"
    return JSONResponse(
        {"detail": hint, "field": str(error["loc"][-1]) if error["loc"] else ""}, status_code=422
    )


@app.exception_handler(IntegrityError)
async def conflict(request: Request, exc: IntegrityError):
    return JSONResponse({"detail": "记录重复或关联数据已变更，请刷新后重试"}, status_code=409)


@app.exception_handler(OperationalError)
async def disconnected(request: Request, exc: OperationalError):
    return JSONResponse({"detail": "暂时无法连接数据库"}, status_code=503)


@api.get("/health")
async def health(db: DB):
    revision = await db.scalar(text("select version_num from alembic_version"))
    if not revision:
        raise HTTPException(503, "数据库尚未初始化")
    return {"status": "ok", "database_revision": revision}


api.include_router(auth.router)
api.include_router(library.router)
api.include_router(notes.router)
api.include_router(search.router)
api.include_router(chat.router)
api.include_router(reviews.router)
api.include_router(knowledge.router)
api.include_router(practice.router)
api.include_router(grading.router)
api.include_router(planning.router)
api.include_router(exams.router)
api.include_router(learning.router)
app.include_router(api)
