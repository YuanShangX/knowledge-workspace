from datetime import datetime
from typing import Literal

from pydantic import ConfigDict, Field, PositiveInt, model_validator

from app.schemas.library import Mutation

Mode = Literal["rag", "general"]


class Title(Mutation):
    title: str = Field(min_length=1, max_length=255)
    model_config = ConfigDict(str_strip_whitespace=True)


class ChatInfo(Title):
    model_config = ConfigDict(from_attributes=True)
    id: int
    default_mode: Mode
    scope_folder_id: int | None
    scope_document_id: int | None
    scope_lost: bool
    updated_at: datetime


class Ask(Mutation):
    question: str = Field(min_length=1, max_length=12000)
    mode: Mode
    all_library: bool = False
    folder_id: PositiveInt | None = None
    document_id: PositiveInt | None = None
    reading_id: PositiveInt | None = None
    page_no: PositiveInt | None = None
    selection: str | None = Field(default=None, max_length=30000)
    image: str | None = Field(default=None, max_length=10000000)

    @model_validator(mode="after")
    def validate_scope(self):
        if not self.question.strip():
            raise ValueError("请输入问题")
        if sum(map(bool, (self.all_library, self.folder_id, self.document_id))) > 1:
            raise ValueError("仅支持一个检索范围")
        if self.mode == "general" and (self.all_library or self.folder_id or self.document_id):
            raise ValueError("通用模式不接受检索范围")
        return self
