from typing import Annotated

from pydantic import ConfigDict, Field, PositiveInt

from app.schemas.library import Mutation
from app.schemas.review import Sources

Label = Annotated[str, Field(min_length=1, max_length=255)]


class Point(Mutation):
    model_config = ConfigDict(str_strip_whitespace=True)
    name: Label
    parent_id: PositiveInt | None = None
    folder_id: PositiveInt | None = None
    subject: str | None = Field(default=None, max_length=128)
    description: str | None = Field(default=None, max_length=4000)
    related_doc_ids: list[PositiveInt] = Field(default_factory=list, max_length=500)


class Extract(Sources):
    subject: str = Field(min_length=1, max_length=128)
    folder_id: PositiveInt | None = None
    parent_id: PositiveInt | None = None


class Topic(Mutation):
    name: Label
    description: str = Field(min_length=1, max_length=800)
    parent_name: str | None = None
    document_ids: list[PositiveInt] = Field(min_length=1)


class Outline(Mutation):
    topics: list[Topic] = Field(min_length=1, max_length=30)


class ImportOutline(Outline):
    subject: str = Field(min_length=1, max_length=128)
    folder_id: PositiveInt | None = None
    parent_id: PositiveInt | None = None
