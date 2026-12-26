from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Index,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base, Created, HasId, Owned, json_object, owned_fk


class StudyPlan(HasId, Owned, Created, Base):
    __tablename__ = "study_plans"
    __table_args__ = (
        UniqueConstraint("id", "user_id"),
        CheckConstraint("plan_scope IN ('daily','weekly','stage')", name="scope"),
        CheckConstraint("status IN ('active','archived')", name="status"),
        CheckConstraint("end_date >= start_date", name="date_order"),
        CheckConstraint("completion_rate BETWEEN 0 AND 100", name="completion"),
        Index("ix_study_plans_user_status", "user_id", "status", "start_date"),
        {"comment": "阶段、周和日学习计划"},
    )

    title: Mapped[str] = mapped_column(String(255), comment="计划标题")
    plan_scope: Mapped[str] = mapped_column(
        String(16), comment="计划粒度，daily 日、weekly 周、stage 阶段"
    )
    start_date: Mapped[date] = mapped_column(comment="计划开始日期")
    end_date: Mapped[date] = mapped_column(comment="计划结束日期")
    input_snapshot: Mapped[dict] = json_object("生成计划时的掌握度、错题和历史完成率等依据")
    content_md: Mapped[str] = mapped_column(Text, server_default="", comment="Markdown 计划正文")
    completion_rate: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), server_default="0", comment="完成率百分数，范围 0 至 100"
    )
    status: Mapped[str] = mapped_column(
        String(16), server_default="active", comment="计划状态，active 生效或 archived 归档"
    )


class StudyTask(HasId, Owned, Created, Base):
    __tablename__ = "study_tasks"
    __table_args__ = (
        UniqueConstraint("id", "user_id"),
        owned_fk("plan_id", "study_plans"),
        owned_fk("knowledge_point_id", "knowledge_points"),
        CheckConstraint("status IN ('todo','in_progress','done')", name="status"),
        CheckConstraint("created_by IN ('user','plan','agent')", name="created_by"),
        CheckConstraint("estimated_minutes >= 0", name="estimate"),
        Index("ix_study_tasks_user_day_status", "user_id", "scheduled_date", "status"),
        Index("ix_study_tasks_plan", "plan_id"),
        {"comment": "每日待办与学习任务"},
    )

    plan_id: Mapped[int | None] = mapped_column(BigInteger, comment="来源学习计划，独立任务可为空")
    knowledge_point_id: Mapped[int | None] = mapped_column(BigInteger, comment="关联知识点")
    title: Mapped[str] = mapped_column(String(255), comment="任务标题")
    scheduled_date: Mapped[date] = mapped_column(comment="计划执行日期")
    estimated_minutes: Mapped[int | None] = mapped_column(comment="预计学习分钟数")
    status: Mapped[str] = mapped_column(
        String(16),
        server_default="todo",
        comment="任务状态，todo 待办、in_progress 进行中、done 完成",
    )
    created_by: Mapped[str] = mapped_column(
        String(16), server_default="user", comment="创建来源，user 用户、plan 计划或 agent 助手"
    )
    completed_at: Mapped[datetime | None] = mapped_column(comment="实际完成时间")


class FocusSession(HasId, Owned, Base):
    __tablename__ = "focus_sessions"
    __table_args__ = (
        owned_fk("task_id", "study_tasks"),
        CheckConstraint("status IN ('running','completed','aborted')", name="status"),
        CheckConstraint("planned_minutes > 0 AND actual_seconds >= 0", name="duration"),
        CheckConstraint("ended_at >= started_at", name="time_order"),
        CheckConstraint("(status = 'running') = (ended_at IS NULL)", name="end_state"),
        Index("ix_focus_sessions_user_time", "user_id", "started_at"),
        Index(
            "uq_focus_sessions_running_user",
            "user_id",
            unique=True,
            postgresql_where=text("status = 'running'"),
        ),
        {"comment": "番茄钟计时与专注历史"},
    )

    task_id: Mapped[int | None] = mapped_column(BigInteger, comment="关联待办，独立计时可为空")
    planned_minutes: Mapped[int] = mapped_column(comment="计划专注分钟数")
    actual_seconds: Mapped[int] = mapped_column(server_default="0", comment="实际专注秒数")
    status: Mapped[str] = mapped_column(
        String(16),
        server_default="running",
        comment="计时状态，running 进行中、completed 完成、aborted 中止",
    )
    started_at: Mapped[datetime] = mapped_column(server_default=func.now(), comment="计时开始时间")
    ended_at: Mapped[datetime | None] = mapped_column(comment="计时结束时间")
