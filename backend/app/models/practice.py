from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Index,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    false,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base, Created, HasId, Owned, json_array, owned_fk


class Question(HasId, Owned, Created, Base):
    __tablename__ = "questions"
    __table_args__ = (
        UniqueConstraint("id", "user_id"),
        owned_fk("knowledge_point_id", "knowledge_points"),
        CheckConstraint(
            "question_type IN ('single','multiple','judge','short','calc')", name="question_type"
        ),
        CheckConstraint("difficulty IN ('easy','medium','hard')", name="difficulty"),
        CheckConstraint("source_type IN ('ai_gen','homework')", name="source"),
        Index("ix_questions_user_point", "user_id", "knowledge_point_id"),
        {"comment": "个人结构化题库"},
    )

    knowledge_point_id: Mapped[int | None] = mapped_column(BigInteger, comment="关联知识点")
    question_type: Mapped[str] = mapped_column(
        String(16), comment="题型，single 单选、multiple 多选、judge 判断、short 简答、calc 计算"
    )
    difficulty: Mapped[str] = mapped_column(String(16), comment="难度，easy、medium 或 hard")
    stem_md: Mapped[str] = mapped_column(Text, comment="Markdown 题干")
    options: Mapped[list] = json_array("题目选项")
    correct_answer: Mapped[str] = mapped_column(Text, comment="参考答案")
    explanation_md: Mapped[str | None] = mapped_column(Text, comment="Markdown 解析")
    source_type: Mapped[str] = mapped_column(
        String(16), server_default="ai_gen", comment="题目来源，ai_gen 生成或 homework 作业"
    )


class ExamPaper(HasId, Owned, Created, Base):
    __tablename__ = "exam_papers"
    __table_args__ = (
        UniqueConstraint("id", "user_id"),
        CheckConstraint("jsonb_typeof(items) = 'array'", name="items"),
        CheckConstraint("status IN ('draft','completed')", name="status"),
        CheckConstraint(
            "total_score >= 0 AND obtained_score BETWEEN 0 AND total_score", name="scores"
        ),
        Index("ix_exam_papers_user_created", "user_id", "created_at"),
        {"comment": "测试卷及提交成绩"},
    )

    title: Mapped[str] = mapped_column(String(255), comment="试卷标题")
    subject: Mapped[str | None] = mapped_column(String(128), comment="考试科目")
    items: Mapped[list[dict]] = json_array("按顺序保存题目 ID 和每题分值")
    total_score: Mapped[Decimal] = mapped_column(
        Numeric(9, 2), server_default="0", comment="试卷总分"
    )
    obtained_score: Mapped[Decimal | None] = mapped_column(
        Numeric(9, 2), comment="实际得分，待批改时可为空"
    )
    status: Mapped[str] = mapped_column(
        String(16), server_default="draft", comment="试卷状态，draft 草稿或 completed 已完成"
    )
    submitted_at: Mapped[datetime | None] = mapped_column(comment="交卷时间")


class QuestionAttempt(HasId, Owned, Created, Base):
    __tablename__ = "question_attempts"
    __table_args__ = (
        owned_fk("question_id", "questions", cascade=True),
        owned_fk("paper_id", "exam_papers"),
        CheckConstraint("score_awarded >= 0", name="score"),
        Index("ix_attempts_user_question", "user_id", "question_id", "created_at"),
        Index("ix_attempts_user_paper", "user_id", "paper_id"),
        {"comment": "在线练习和试卷的逐题作答记录"},
    )

    question_id: Mapped[int] = mapped_column(BigInteger, comment="作答题目")
    paper_id: Mapped[int | None] = mapped_column(BigInteger, comment="所属试卷，独立练习时为空")
    user_answer: Mapped[str] = mapped_column(Text, comment="学生提交的答案")
    is_correct: Mapped[bool | None] = mapped_column(comment="判分结果，未判分时可为空")
    score_awarded: Mapped[Decimal | None] = mapped_column(Numeric(9, 2), comment="本次得分")
    ai_feedback: Mapped[str | None] = mapped_column(Text, comment="本次作答的 AI 反馈")


class WrongQuestion(HasId, Owned, Base):
    __tablename__ = "wrong_questions"
    __table_args__ = (
        owned_fk("question_id", "questions"),
        owned_fk("knowledge_point_id", "knowledge_points"),
        CheckConstraint("wrong_count >= 1 AND review_count >= 0", name="counts"),
        CheckConstraint("jsonb_typeof(question_snapshot) = 'object'", name="snapshot"),
        Index("ix_wrong_questions_user_mastered_time", "user_id", "is_mastered", "last_wrong_at"),
        Index("ix_wrong_questions_user_point", "user_id", "knowledge_point_id"),
        Index(
            "uq_wrong_questions_user_question",
            "user_id",
            "question_id",
            unique=True,
            postgresql_where=text("question_id IS NOT NULL"),
        ),
        {"comment": "练习错题及作业错题快照"},
    )

    question_id: Mapped[int | None] = mapped_column(
        BigInteger, comment="来源题库 ID，外部作业可为空"
    )
    knowledge_point_id: Mapped[int | None] = mapped_column(BigInteger, comment="关联知识点")
    question_snapshot: Mapped[dict] = mapped_column(JSONB, comment="原题、答案和解析快照")
    user_wrong_answer: Mapped[str | None] = mapped_column(Text, comment="学生的错误答案")
    error_type: Mapped[str | None] = mapped_column(String(64), comment="错因分类")
    wrong_count: Mapped[int] = mapped_column(server_default="1", comment="累计出错次数")
    review_count: Mapped[int] = mapped_column(server_default="0", comment="复习次数")
    is_mastered: Mapped[bool] = mapped_column(server_default=false(), comment="是否已掌握")
    last_wrong_at: Mapped[datetime] = mapped_column(
        server_default=func.now(), comment="最近一次出错时间"
    )
