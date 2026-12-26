from typing import Annotated, Literal

from pydantic import ConfigDict, Field

from app.schemas.library import Mutation


class StageRequest(Mutation):
    days: Literal[7, 30, 90] = 7


class Remember(Mutation):
    model_config = ConfigDict(str_strip_whitespace=True)
    text: str = Field(min_length=1, max_length=1800)


class Evaluation(Mutation):
    model_config = ConfigDict(str_strip_whitespace=True)
    summary: str = Field(min_length=1, max_length=500)
    evidence: list[Annotated[str, Field(min_length=1, max_length=220)]] = Field(
        min_length=1, max_length=5
    )
    actions: list[Annotated[str, Field(min_length=1, max_length=220)]] = Field(
        min_length=1, max_length=5
    )
    limitations: str = Field(min_length=1, max_length=300)
