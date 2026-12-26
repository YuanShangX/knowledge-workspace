from datetime import date
from typing import Annotated, Literal

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    SecretStr,
    field_validator,
)


def validate_password(value: SecretStr) -> SecretStr:
    password = value.get_secret_value()
    if len(password.strip()) < 8 or len(password.encode()) > 72:
        raise ValueError("密码至少 8 个有效字符且不超过 72 字节")
    return value


Password = Annotated[SecretStr, AfterValidator(validate_password)]


class Credentials(BaseModel):
    username: str = Field(min_length=2, max_length=64)
    password: Password

    @field_validator("username", mode="before")
    @classmethod
    def normalize(cls, value):
        if (
            not isinstance(value, str)
            or not 2 <= len(value.strip()) <= 64
            or not value.strip().replace("-", "").replace("_", "").isalnum()
        ):
            raise ValueError("用户名需为 2 至 64 位，可使用中文、字母、数字、短横线和下划线")
        return value.strip()


class Register(Credentials):
    email: EmailStr | None = None


class ChangePassword(BaseModel):
    current_password: Password
    new_password: Password


class Profile(BaseModel):
    model_config = ConfigDict(from_attributes=True, str_strip_whitespace=True, extra="forbid")
    target_exam_type: str | None = Field(default=None, max_length=64)
    target_exam_date: date | None = None
    target_subjects: list[Annotated[str, Field(min_length=1, max_length=64)]] = Field(
        default_factory=list, max_length=30
    )
    preferred_style: str | None = Field(default=None, max_length=128)
    answer_detail: Literal["简短", "适中", "详细"] | None = None
    agent_memory_notes: str | None = Field(default=None, max_length=1800)
    daily_study_minutes: int | None = Field(default=None, ge=0, le=1440)

    @field_validator("target_subjects")
    @classmethod
    def unique_subjects(cls, subjects):
        return list(dict.fromkeys(subjects))


class Account(BaseModel):
    id: int
    username: str
    email: str | None
    profile: Profile
