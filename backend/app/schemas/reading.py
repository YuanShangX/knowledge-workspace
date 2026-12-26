from datetime import datetime
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, PositiveInt

from app.schemas.library import Mutation, Name

Coord = Annotated[float, Field(ge=0, le=1, allow_inf_nan=False, strict=True)]


def positive_rect(rect: tuple[float, float, float, float]):
    x, y, x1, y1 = rect
    if x >= x1 or y >= y1:
        raise ValueError("矩形区域必须有正宽度与高度")
    return rect


Rect = Annotated[tuple[Coord, Coord, Coord, Coord], AfterValidator(positive_rect)]


class HighlightInput(Mutation):
    page_no: PositiveInt
    selected_text: str = Field(min_length=1, max_length=30000)
    rects: list[Rect] = Field(min_length=1, max_length=500)
    color: Literal["yellow", "mint", "pink"] = "yellow"
    comment: str | None = Field(default=None, max_length=2000)


class HighlightInfo(HighlightInput):
    model_config = ConfigDict(from_attributes=True)
    id: int
    document_id: int
    created_at: datetime


def note_title(name: str) -> str:
    stem = name[:-3] if name.lower().endswith(".md") else name
    if not stem.strip() or len(stem) > 252:
        raise ValueError("笔记标题需为 1 至 252 个字符")
    return name


NoteTitle = Annotated[Name, AfterValidator(note_title)]


class CreateNote(Mutation):
    title: NoteTitle
    folder_id: PositiveInt | None = None
    content_md: str = Field(default="", max_length=2000000)


class NoteVersion(Mutation):
    expected_updated_at: datetime


class UpdateNote(NoteVersion):
    content_md: str = Field(max_length=2000000)


class NoteInfo(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    title: str
    content_md: str
    note_type: str
    folder_id: int | None
    document_id: int | None
    updated_at: datetime
