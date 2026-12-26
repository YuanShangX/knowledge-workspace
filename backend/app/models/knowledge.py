from datetime import datetime
from decimal import Decimal

from sqlalchemy import BigInteger, CheckConstraint, Index, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base, HasId, Owned, json_array, owned_fk


class KnowledgePoint(HasId, Owned, Base):
    __tablename__ = "knowledge_points"
    __table_args__ = (
        UniqueConstraint("id", "user_id"),
        owned_fk("folder_id", "folders"),
        owned_fk("parent_id", "knowledge_points"),
        CheckConstraint("parent_id <> id", name="not_own_parent"),
        CheckConstraint("btrim(name) <> ''", name="name_not_blank"),
        CheckConstraint("jsonb_typeof(related_doc_ids) = 'array'", name="related_doc_ids"),
        Index("ix_knowledge_points_user_parent", "user_id", "parent_id"),
        Index("ix_knowledge_points_user_folder", "user_id", "folder_id"),
        {"comment": "用户的层级知识点目录"},
    )

    folder_id: Mapped[int | None] = mapped_column(BigInteger, comment="关联资料文件夹")
    parent_id: Mapped[int | None] = mapped_column(BigInteger, comment="上级知识点")
    name: Mapped[str] = mapped_column(String(255), comment="知识点名称")
    subject: Mapped[str | None] = mapped_column(String(128), comment="所属科目")
    description: Mapped[str | None] = mapped_column(Text, comment="知识点说明")
    related_doc_ids: Mapped[list[int]] = json_array("相关文档 ID 列表，读取时按当前用户过滤")


class UserKnowledgeState(HasId, Owned, Base):
    __tablename__ = "user_knowledge_states"
    __table_args__ = (
        owned_fk("knowledge_point_id", "knowledge_points", cascade=True),
        CheckConstraint("mastery_score BETWEEN 0 AND 100", name="mastery"),
        CheckConstraint("practice_count >= 0 AND wrong_count >= 0", name="counts"),
        Index("ix_knowledge_states_user_mastery", "user_id", "mastery_score"),
        {"comment": "知识点掌握度与学习统计"},
    )

    knowledge_point_id: Mapped[int] = mapped_column(
        BigInteger, unique=True, comment="知识点，每个知识点至多一条当前状态"
    )
    mastery_score: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), server_default="0", comment="掌握度百分数，范围为 0 至 100"
    )
    practice_count: Mapped[int] = mapped_column(server_default="0", comment="累计练习次数")
    wrong_count: Mapped[int] = mapped_column(server_default="0", comment="累计出错次数")
    last_studied_at: Mapped[datetime | None] = mapped_column(comment="最近学习时间")
    last_reviewed_at: Mapped[datetime | None] = mapped_column(comment="最近复习时间")
    ai_evaluation: Mapped[str | None] = mapped_column(Text, comment="AI 薄弱点分析和建议")
