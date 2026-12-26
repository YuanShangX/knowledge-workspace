from datetime import date, timedelta
from typing import Annotated, Literal

from pydantic import Field, PositiveInt, StringConstraints, model_validator

from app.schemas.library import Mutation
from app.schemas.review import Sources

TaskTitle = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]
Minutes = Annotated[int, Field(ge=1, le=1440)]
TaskStatus = Literal["todo", "in_progress", "done"]


class NewTask(Mutation):
    title: TaskTitle
    scheduled_date: date
    estimated_minutes: Minutes | None = None
    knowledge_point_id: PositiveInt | None = None


class EditTask(Mutation):
    title: TaskTitle | None = None
    scheduled_date: date | None = None
    estimated_minutes: Minutes | None = None
    knowledge_point_id: PositiveInt | None = None
    status: TaskStatus | None = None

    @model_validator(mode="after")
    def required(self):
        if any(
            getattr(self, k) is None
            for k in self.model_fields_set & {"title", "scheduled_date", "status"}
        ):
            raise ValueError("任务标题、日期和状态不能为空")
        return self


class TaskFilter(Mutation):
    start: date | None = None
    end: date | None = None
    status: TaskStatus | None = None
    plan_id: PositiveInt | None = None

    @model_validator(mode="after")
    def order(self):
        if self.start and self.end and self.start > self.end:
            raise ValueError("起止日期顺序不正确")
        return self


class StartFocus(Mutation):
    planned_minutes: Literal[25, 50]
    task_id: PositiveInt | None = None


class BuildPlan(Sources):
    title: TaskTitle
    plan_scope: Literal["daily", "weekly", "stage"]
    start_date: date
    end_date: date | None = None
    daily_minutes: Minutes | None = None
    focus: str = Field(default="", max_length=1000)
    replace_plan_id: PositiveInt | None = None

    @model_validator(mode="after")
    def dates(self):
        if self.start_date > date.max - timedelta(days=30):
            raise ValueError("日期超出支持范围")
        if self.plan_scope != "stage":
            finish = self.start_date + timedelta(days=6 if self.plan_scope == "weekly" else 0)
            if self.end_date and self.end_date != finish:
                raise ValueError("日计划为一天，周计划为连续七天")
            self.end_date = finish
        if not self.end_date or not 0 <= (self.end_date - self.start_date).days < 31:
            raise ValueError("请选择 1 至 31 天的计划范围")
        return self


class PlannedTask(NewTask):
    estimated_minutes: Minutes


class GeneratedPlan(Mutation):
    content_md: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=20000)
    ]
    tasks: list[PlannedTask] = Field(min_length=1, max_length=124)
