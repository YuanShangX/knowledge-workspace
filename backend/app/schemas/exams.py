"""Validated public facts shared by the catalogue importer, HTTP API and agent tools."""

from datetime import date
from decimal import Decimal
from typing import Annotated, Literal, Self
from urllib.parse import urlsplit

from pydantic import AfterValidator, ConfigDict, Field, HttpUrl, TypeAdapter, model_validator

from app.schemas.library import Mutation


def official_link(value: str) -> str:
    url = TypeAdapter(HttpUrl).validate_python(value)
    host = url.host or ""
    if (
        url.username
        or url.password
        or url.port not in (80, 443)
        or not (
            host.endswith((".edu.cn", ".gov.cn", ".chsi.com.cn", ".ruankao.org.cn", ".cpta.com.cn"))
            or host in {"chsi.com.cn", "ruankao.org.cn", "cpta.com.cn"}
        )
        or urlsplit(value).hostname != host
    ):
        raise ValueError("仅可导入已核对的考试主管部门或学校官方链接")
    return str(url)


OfficialURL = Annotated[str, AfterValidator(official_link)]
Title = Annotated[str, Field(min_length=1, max_length=128)]
Score = Annotated[Decimal, Field(ge=0, max_digits=7, decimal_places=2)]


class PublicData(Mutation):
    model_config = ConfigDict(str_strip_whitespace=True)


class Link(PublicData):
    label: Title
    url: OfficialURL


class Stage(PublicData):
    stage: Literal["报名", "准考证", "考试", "查分"]
    start: date | None = None
    end: date | None = None
    note: str | None = Field(None, max_length=240)

    @model_validator(mode="after")
    def valid_range(self) -> Self:
        if self.end and (not self.start or self.end < self.start):
            raise ValueError("日程结束日期早于开始日期")
        return self


class Exam(PublicData):
    checked_on: date
    exam_code: str = Field(pattern=r"^[a-z][a-z0-9_-]{1,63}$")
    exam_name: Title
    cycle: str = Field(min_length=1, max_length=120)
    description: str = Field(min_length=1, max_length=1000)
    subjects: list[Title] = Field(min_length=1, max_length=30)
    timeline: list[Stage]
    official_links: list[Link] = Field(min_length=1, max_length=15)

    @model_validator(mode="after")
    def cycle_order(self) -> Self:
        if [x.stage for x in self.timeline] != ["报名", "准考证", "考试", "查分"]:
            raise ValueError("请按顺序填写完整的考试阶段，未知日期留空")
        days = [x.start for x in self.timeline if x.start]
        if days != sorted(days):
            raise ValueError("考试阶段顺序与日期不符")
        return self


class Program(PublicData):
    major_code: str | None = Field(None, pattern="^[A-Za-z0-9]{2,32}$")
    major_name: Title
    exam_subjects: str | None = None
    enroll_count: int | None = Field(None, ge=0)
    retest_score_line: str | None = Field(None, max_length=255)
    min_admit_score: Score | None = None
    avg_admit_score: Score | None = None
    ratio_note: str | None = Field(None, max_length=255)

    @model_validator(mode="after")
    def scores(self) -> Self:
        if (
            self.min_admit_score is not None
            and self.avg_admit_score is not None
            and self.min_admit_score > self.avg_admit_score
        ):
            raise ValueError("录取最低分不应高于平均分")
        return self


class Cohort(PublicData):
    school_name: Title
    college_name: Title | None = None
    study_type: str = Field(min_length=1, max_length=80)
    year: int = Field(ge=1900, le=9999)
    count_note: str | None = Field(None, max_length=255)
    checked_on: date
    source_url: OfficialURL
    official_links: list[Link] = Field(default_factory=list, max_length=12)
    programs: list[Program] = Field(min_length=1)


class ExamFilter(PublicData):
    query: str = Field(
        "",
        max_length=128,
        description="考试简称、关键字或代码，例如考研、四六级、教资、考公、考编、软考",
    )


class SchoolFilter(PublicData):
    school: str = Field("", max_length=128, description="院校全名或关键字")
    major: str = Field("", max_length=128, description="专业名或含前导零的专业代码")
    year: int | None = Field(None, ge=1900, le=9999)
    page: int = Field(1, ge=1, le=100000)
    size: int = Field(9, ge=1, le=36)
