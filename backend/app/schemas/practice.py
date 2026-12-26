from datetime import date
from typing import Annotated, Literal

from pydantic import Field, PositiveInt, StringConstraints, model_validator

from app.schemas.library import Mutation, Name
from app.schemas.reading import NoteTitle
from app.schemas.review import Sources

Kind = Literal["single", "multiple", "judge", "short", "calc"]
Difficulty = Literal["easy", "medium", "hard"]
Body = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=8000)]
Choice = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1500)]
Answer = Annotated[str, StringConstraints(strip_whitespace=True, max_length=8000)]
Category = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=64)]


class Generate(Sources):
    title: Name
    subject: str | None = Field(default=None, max_length=128)
    knowledge_point_id: PositiveInt | None = None
    question_types: list[Kind] = Field(min_length=1, max_length=5)
    count: int = Field(ge=1, le=20)
    difficulty: Difficulty = "medium"
    paper: bool = False

    @model_validator(mode="after")
    def check_types(self):
        if len(set(self.question_types)) != len(self.question_types) or self.count < len(
            self.question_types
        ):
            raise ValueError("题型不可重复，题目数量不能少于所选题型数量")
        return self


class GeneratedItem(Mutation):
    question_type: Kind
    stem_md: Body
    options: list[Choice] = Field(default_factory=list, max_length=8)
    correct_answer: Body
    explanation_md: Body

    @model_validator(mode="after")
    def verify(self):
        if self.question_type in {"single", "multiple"}:
            if len(self.options) < 2 or len(set(self.options)) != len(self.options):
                raise ValueError("选项不能为空或重复")
            self.correct_answer = normalize_choice(
                self.question_type, self.options, self.correct_answer
            )
            if self.question_type == "multiple" and len(self.correct_answer) < 2:
                raise ValueError("多选题必须有至少两个正确选项")
        elif self.options:
            raise ValueError("非选择题不应提供选项")
        elif self.question_type == "judge" and self.correct_answer not in ("正确", "错误"):
            raise ValueError("判断题答案只能是正确或错误")
        return self


def normalize_choice(kind: str, options: list, answer: str) -> str:
    text = answer.upper().replace(",", "").replace("，", "").replace(" ", "")
    if (
        not text
        or len(set(text)) != len(text)
        or not set(text) <= set("ABCDEFGH"[: len(options)])
        or kind == "single"
        and len(text) != 1
    ):
        raise ValueError("请选择题目列出的有效选项")
    return "".join(sorted(text))


class Batch(Mutation):
    questions: list[GeneratedItem] = Field(min_length=1, max_length=20)

    @model_validator(mode="after")
    def unique(self):
        if len({q.stem_md for q in self.questions}) != len(self.questions):
            raise ValueError("题干不应重复")
        return self


class SaveQuestions(Batch):
    title: Name
    subject: str | None = Field(default=None, max_length=128)
    knowledge_point_id: PositiveInt | None = None
    difficulty: Difficulty
    paper: bool = False


class SubmitQuestion(Mutation):
    answer: Answer
    previous_attempt_id: PositiveInt | None


class SubmitPaper(Mutation):
    answers: dict[PositiveInt, Answer] = Field(min_length=1, max_length=20)


class Rubric(Mutation):
    percentage: int = Field(strict=True, ge=0, le=100)
    feedback: Body
    error_type: Category | None

    @model_validator(mode="after")
    def require_reason(self):
        if self.percentage < 100 and not self.error_type:
            raise ValueError("失分需给出错因分类")
        return self


class WrongFilter(Mutation):
    knowledge_point_id: PositiveInt | None = None
    error_type: Category | None = None
    mastered: bool | None = None
    start: date | None = None
    end: date | None = None

    @model_validator(mode="after")
    def ordered(self):
        if self.start and self.end and self.end < self.start:
            raise ValueError("结束日期不能早于开始日期")
        return self


class WrongSummary(WrongFilter):
    title: NoteTitle
    target_folder_id: PositiveInt | None = None


class UpdateWrong(Mutation):
    is_mastered: bool | None = None
    error_type: Category | None = None
    reviewed: bool = False
