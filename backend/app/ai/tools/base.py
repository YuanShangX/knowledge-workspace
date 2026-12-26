import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any

from fastapi import HTTPException
from langchain_core.tools import StructuredTool
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.models import Document
from app.schemas.chat import Ask
from app.services.library import descendants
from app.services.owned import owned

from .results import for_model, result_link

log = logging.getLogger(__name__)


class StudyTool(StructuredTool):
    """LangChain normally discards unexpected arguments on zero-field schemas."""

    def _to_args_and_kwargs(self, tool_input, tool_call_id):
        schema = self.args_schema
        if isinstance(schema, type) and issubclass(schema, BaseModel) and not schema.model_fields:
            schema.model_validate(tool_input)
        return super()._to_args_and_kwargs(tool_input, tool_call_id)


@dataclass
class Turn:
    uid: int
    request: Ask
    factory: async_sessionmaker
    thread: str
    citations: list[dict] = field(default_factory=list)
    trace: list[dict] = field(default_factory=list)
    general: set[str] = field(default_factory=set)
    profile: dict = field(default_factory=dict)
    session_id: int | None = None

    def scoped(self, data):
        """Keep indirect RAG calls inside the current conversation's retrieval scope."""
        if self.request.mode != "rag":
            raise HTTPException(403, "通用模式无法检索学习资料")
        if self.request.document_id:
            return data.model_copy(
                update={
                    "document_ids": [self.request.document_id],
                    "folder_ids": [],
                    "all_library": False,
                }
            )
        if self.request.folder_id:
            return data.model_copy(
                update={
                    "folder_ids": [self.request.folder_id],
                    "document_ids": [],
                    "all_library": False,
                }
            )
        if not (data.document_ids or data.folder_ids or getattr(data, "knowledge_point_id", None)):
            return data.model_copy(update={"all_library": True})
        return data

    async def check_doc(self, db: AsyncSession, doc_id: int):
        doc = await owned(db, Document, doc_id, self.uid)
        if (
            self.request.mode != "rag"
            or self.request.document_id
            and self.request.document_id != doc_id
        ):
            raise HTTPException(403, "文档超出当前范围")
        if self.request.folder_id and doc.folder_id not in await descendants(
            db, self.uid, self.request.folder_id
        ):
            raise HTTPException(403, "文档超出当前目录范围")
        if not doc.is_indexed:
            raise HTTPException(403, "文档已移出索引")
        return doc

    def cite(self, hits: list[dict]):
        seen = {h["chunk_id"] for h in self.citations}
        for hit in hits:
            if hit["chunk_id"] not in seen:
                self.citations.append(hit)
                seen.add(hit["chunk_id"])

    def tool(
        self,
        name: str,
        description: str,
        schema: type[BaseModel],
        action: Callable[..., Awaitable[Any]],
        *,
        general: bool = False,
    ) -> StructuredTool:
        if general:
            self.general.add(name)

        async def invoke(**kwargs):
            record = {"name": name, "status": "running"}
            self.trace.append(record)
            try:
                if self.request.mode == "general" and not general:
                    raise HTTPException(403, "当前模式不可访问资料")
                async with self.factory() as db:
                    result = await action(db, schema.model_validate(kwargs))
                record["status"] = "done"
                link = result_link(name, result)
                if link:
                    record["link"] = link
                return for_model(result)
            except HTTPException as exc:
                record["status"] = "error"
                return "操作未完成。" + str(exc.detail)
            except Exception as exc:
                log.warning("Study tool %s failed (%s)", name, type(exc).__name__)
                record["status"] = "error"
                return "工具执行遇到错误，请告知用户本次操作未完成。"

        def invalid(_error):
            self.trace.append({"name": name, "status": "error"})
            return "参数错误，请检查输入，不要编造记录编号。"

        return StudyTool.from_function(
            coroutine=invoke,
            name=name,
            description=description,
            args_schema=schema,
            handle_validation_error=invalid,
        )
