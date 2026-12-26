from datetime import datetime
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, PositiveInt


def clean_name(name: str) -> str:
    name = name.strip()
    if (
        not name
        or len(name) > 255
        or name in {".", ".."}
        or any(c in '/\\:*?"<>|' or ord(c) < 32 for c in name)
    ):
        raise ValueError("名称不能为空或包含路径和特殊字符，长度不超过 255")
    return name


Name = Annotated[str, AfterValidator(clean_name)]


class Mutation(BaseModel):
    model_config = ConfigDict(extra="forbid")


class NewFolder(Mutation):
    name: Name
    parent_id: PositiveInt | None = None


class ChangeFolder(Mutation):
    name: Name | None = None
    parent_id: PositiveInt | None = None


class ChangeDocument(Mutation):
    file_name: Name | None = None
    folder_id: PositiveInt | None = None
    is_indexed: bool | None = None
    retry: bool = False


class FolderInfo(NewFolder):
    model_config = ConfigDict(from_attributes=True)
    id: int
    created_at: datetime
    sort_order: int


class FileInfo(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    folder_id: int | None
    file_name: str
    file_size: int
    file_type: str
    page_count: int | None
    parse_status: str
    is_indexed: bool
    error_msg: str | None
    created_at: datetime
    updated_at: datetime
    note_id: int | None = None


class Library(BaseModel):
    folders: list[FolderInfo]
    documents: list[FileInfo]
