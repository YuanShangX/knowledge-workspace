from datetime import date

from sqlalchemy import BigInteger, CheckConstraint, ForeignKey, String, Text, true
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base, Created, HasId, Updated, json_array, json_object


class User(HasId, Created, Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("btrim(username) <> ''", name="username_not_blank"),
        {"comment": "用户账号"},
    )

    username: Mapped[str] = mapped_column(String(64), unique=True, comment="登录用户名")
    email: Mapped[str | None] = mapped_column(
        String(254), unique=True, comment="邮箱，已填写时唯一"
    )
    password_hash: Mapped[str] = mapped_column(String(255), comment="密码哈希值")
    is_active: Mapped[bool] = mapped_column(server_default=true(), comment="账号是否启用")
    auth_version: Mapped[int] = mapped_column(
        BigInteger, server_default="0", comment="登录凭证版本，改密或退出时递增"
    )


class UserProfile(Updated, Base):
    __tablename__ = "user_profiles"
    __table_args__ = (
        CheckConstraint("daily_study_minutes BETWEEN 0 AND 1440", name="study_minutes"),
        CheckConstraint("jsonb_typeof(target_subjects) = 'array'", name="subjects_array"),
        CheckConstraint("answer_detail IN ('简短','适中','详细')", name="answer_detail"),
        CheckConstraint("jsonb_typeof(stage_report) = 'object'", name="stage_report_object"),
        {"comment": "学习目标、讲解偏好与伴学记忆"},
    )

    user_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
        autoincrement=False,
        comment="用户主键，每个账号至多一份画像",
    )
    target_exam_type: Mapped[str | None] = mapped_column(String(64), comment="当前学习或备考目标")
    target_exam_date: Mapped[date | None] = mapped_column(comment="目标考试日期")
    target_subjects: Mapped[list[str]] = json_array("目标科目列表")
    preferred_style: Mapped[str | None] = mapped_column(String(128), comment="偏好的讲解方式")
    daily_study_minutes: Mapped[int | None] = mapped_column(comment="每日可用学习时长，单位为分钟")
    agent_memory_notes: Mapped[str | None] = mapped_column(Text, comment="学习画像与薄弱点摘要")
    answer_detail: Mapped[str | None] = mapped_column(String(16), comment="学生选定的讲解详略程度")
    stage_report: Mapped[dict] = json_object("最近一次阶段评价和生成依据")
