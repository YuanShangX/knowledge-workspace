from typing import Annotated, Literal

from pydantic import Field, PositiveInt, StringConstraints, model_validator

from app.schemas.library import Mutation
from app.schemas.practice import Body, Category
from app.schemas.reading import Rect


class MarkedItem(Mutation):
    question_no: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=32)
    ]
    judgment: Literal["correct", "wrong", "partial"]
    bbox: Rect
    confidence: float = Field(ge=0, le=1, allow_inf_nan=False, strict=True)
    error_type: Category | None
    short_comment: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)
    ]
    detailed_explanation: Body
    ocr_question_text: Body
    student_answer_text: str = Field(max_length=8000)
    reference_answer: Body
    knowledge_point_id: PositiveInt | None

    @model_validator(mode="after")
    def check_reason(self):
        if self.judgment != "correct" and not self.error_type:
            raise ValueError("失分题必须提供错因")
        return self


class PageResult(Mutation):
    page_no: PositiveInt
    items: list[MarkedItem] = Field(max_length=100)

    @model_validator(mode="after")
    def verify(self):
        if len({(m.question_no, m.bbox) for m in self.items}) != len(self.items):
            raise ValueError("不能重复批改同一题")
        return self


class ConfirmGrading(Mutation):
    item_ids: list[PositiveInt] = Field(min_length=1, max_length=5000)
    confirmed: Literal[True]


class Correction(Mutation):
    knowledge_point_id: PositiveInt | None
    judgment: Literal["correct", "wrong", "partial"]
    error_type: Category | None
    reference_answer: Body
    student_answer_text: str = Field(max_length=8000)
    detailed_explanation: Body
    ocr_question_text: Body

    @model_validator(mode="after")
    def validate_correction(self):
        if self.judgment != "correct" and not self.error_type:
            raise ValueError("请填写错误原因")
        return self
