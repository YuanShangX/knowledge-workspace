"""The application only uses the project's database login."""

from functools import lru_cache
from pathlib import Path
from typing import Annotated

from psycopg.conninfo import make_conninfo
from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL

WORKSPACE = Path(__file__).resolve().parents[3]
Identifier = Annotated[str, Field(pattern=r"^[a-z][a-z0-9_]{0,62}$")]


class DatabaseSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=WORKSPACE / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        hide_input_in_errors=True,
    )

    db_host: str = "127.0.0.1"
    db_port: int = Field(default=5432, ge=1, le=65535)
    db_name: Identifier = "knowledge_workspace"
    db_user: Identifier = "knowledge_app"
    db_password: SecretStr = Field(min_length=1)

    def url(self, *, asynchronous: bool = False) -> URL:
        return URL.create(
            "postgresql+asyncpg" if asynchronous else "postgresql+psycopg",
            username=self.db_user,
            password=self.db_password.get_secret_value(),
            host=self.db_host,
            port=self.db_port,
            database=self.db_name,
        )

    def conninfo(self) -> str:
        """libpq connection string for psycopg and the LangGraph checkpointer."""
        return make_conninfo(
            host=self.db_host,
            port=self.db_port,
            dbname=self.db_name,
            user=self.db_user,
            password=self.db_password.get_secret_value(),
            connect_timeout=8,
        )


@lru_cache
def get_settings() -> DatabaseSettings:
    return DatabaseSettings()
