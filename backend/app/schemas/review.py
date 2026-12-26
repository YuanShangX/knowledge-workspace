from typing import Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, Field, PositiveInt, model_validator

from app.schemas.library import Mutation
from app.schemas.reading import NoteTitle


class Sources(Mutation):
    folder_ids: list[PositiveInt] = Field(default_factory=list, max_length=100)
    document_ids: list[PositiveInt] = Field(default_factory=list, max_length=500)
    all_library: bool = False


class Review(Sources):
    title: NoteTitle
    target_folder_id: PositiveInt | None = None
    kind: Literal["review", "overview"] = "review"
    session_id: PositiveInt | None = None
    focus: str = Field(default="", max_length=1000)

    @model_validator(mode="after")
    def selection(self):
        if not (self.folder_ids or self.document_ids or self.all_library or self.session_id):
            raise ValueError("请至少选择一份资料、文件夹或会话")
        return self


class ReviewJob(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    title: str
    status: Literal["running", "saving", "completed", "failed", "cancelled"] = "running"
    message: str = "正在核对所选资料和对话"
    note_id: int | None = None
