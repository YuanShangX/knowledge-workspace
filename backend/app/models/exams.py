from datetime import date
from decimal import Decimal

from sqlalchemy import CheckConstraint, Index, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base, HasId, Updated, json_array


class ExamInfo(HasId, Updated, Base):
    __tablename__ = "exam_infos"
    __table_args__ = (
        Index("ix_exam_infos_date", "next_exam_date"),
        {"comment": "考试日程与官方信息"},
    )

    exam_code: Mapped[str] = mapped_column(String(64), unique=True, comment="唯一考试代码")
    exam_name: Mapped[str] = mapped_column(String(128), comment="考试名称")
    description: Mapped[str | None] = mapped_column(Text, comment="考试简介")
    cycle: Mapped[str | None] = mapped_column(String(120), comment="考试年度、批次或适用地区")
    checked_on: Mapped[date | None] = mapped_column(comment="公告核对日期")
    subjects: Mapped[list] = json_array("考试科目列表")
    timeline: Mapped[list] = json_array("报名、准考证、考试和查分等节点")
    next_exam_date: Mapped[date | None] = mapped_column(comment="下次考试日期，未公布时为空")
    official_links: Mapped[list] = json_array("官方报名和资料链接")


class GradSchoolInfo(HasId, Updated, Base):
    __tablename__ = "grad_school_infos"
    __table_args__ = (
        CheckConstraint("enroll_count >= 0", name="enrollment"),
        CheckConstraint("year BETWEEN 1000 AND 9999", name="year"),
        Index("ix_grad_school_major_year", "school_name", "major_code", "year"),
        UniqueConstraint(
            "school_name",
            "college_name",
            "major_code",
            "major_name",
            "year",
            "study_type",
            name="uq_grad_school_program",
            postgresql_nulls_not_distinct=True,
        ),
        {"comment": "考研院校专业与年度招生信息"},
    )

    school_name: Mapped[str] = mapped_column(String(128), comment="院校名称")
    college_name: Mapped[str | None] = mapped_column(String(128), comment="学院名称")
    major_code: Mapped[str | None] = mapped_column(String(32), comment="专业代码，保留前导零")
    major_name: Mapped[str] = mapped_column(String(128), comment="专业名称")
    exam_subjects: Mapped[str | None] = mapped_column(Text, comment="院校公布的考试科目及选考要求")
    year: Mapped[int] = mapped_column(comment="招生年度")
    enroll_count: Mapped[int | None] = mapped_column(comment="招生人数，未公布时为空")
    retest_score_line: Mapped[str | None] = mapped_column(
        String(255), comment="复试分数线及单科要求"
    )
    min_admit_score: Mapped[Decimal | None] = mapped_column(
        Numeric(7, 2), comment="最低录取分数，未公布时为空"
    )
    avg_admit_score: Mapped[Decimal | None] = mapped_column(
        Numeric(7, 2), comment="平均录取分数，未公布时为空"
    )
    ratio_note: Mapped[str | None] = mapped_column(String(255), comment="报录比及统计口径说明")
    source_url: Mapped[str | None] = mapped_column(Text, comment="官方数据来源链接")
    study_type: Mapped[str | None] = mapped_column(String(80), comment="培养方式和招生类别")
    count_note: Mapped[str | None] = mapped_column(String(255), comment="人数与分数统计口径")
    checked_on: Mapped[date | None] = mapped_column(comment="公告核对日期")
    official_links: Mapped[list] = json_array("招生目录与复试线等补充来源")
