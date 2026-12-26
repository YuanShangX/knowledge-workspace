from sqlalchemy import BigInteger, CheckConstraint, ForeignKey, Index, String, Text, false
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base, Created, HasId, Owned, Updated, json_array, owned_fk


class PdfHighlight(HasId, Owned, Created, Base):
    __tablename__ = "pdf_highlights"
    __table_args__ = (
        owned_fk("document_id", "documents", cascade=True),
        CheckConstraint("page_no >= 1", name="page_no"),
        CheckConstraint("jsonb_typeof(rects) = 'array'", name="rects_array"),
        Index("ix_highlights_user_doc_page", "user_id", "document_id", "page_no"),
        {"comment": "PDF 划词高亮与批注"},
    )

    document_id: Mapped[int] = mapped_column(BigInteger, comment="被标注的文档")
    page_no: Mapped[int] = mapped_column(comment="标注页码，从 1 开始")
    selected_text: Mapped[str] = mapped_column(Text, comment="选中的原文")
    rects: Mapped[list] = json_array("相对于页面宽高的归一化矩形列表")
    color: Mapped[str | None] = mapped_column(String(32), comment="高亮颜色")
    comment: Mapped[str | None] = mapped_column(Text, comment="用户批注")


class ChatSession(HasId, Owned, Created, Updated, Base):
    __tablename__ = "chat_sessions"
    __table_args__ = (
        owned_fk("scope_folder_id", "folders"),
        owned_fk("scope_document_id", "documents"),
        CheckConstraint("default_mode IN ('rag','general')", name="default_mode"),
        CheckConstraint("scope_folder_id IS NULL OR scope_document_id IS NULL", name="one_scope"),
        CheckConstraint(
            "btrim(thread_id) <> '' AND left(thread_id, 8) <> 'grading:'", name="study_thread"
        ),
        Index("ix_chat_sessions_user_updated", "user_id", "updated_at"),
        {"comment": "主伴学助手的会话与检索范围"},
    )

    title: Mapped[str] = mapped_column(String(255), comment="会话标题")
    thread_id: Mapped[str] = mapped_column(
        String(128), unique=True, comment="主伴学检查点线程 ID，禁止使用批改前缀"
    )
    default_mode: Mapped[str] = mapped_column(
        String(16), server_default="rag", comment="默认模式，rag 资料增强、general 通用问答"
    )
    scope_folder_id: Mapped[int | None] = mapped_column(
        BigInteger, comment="限定检索文件夹，覆盖所有子目录"
    )
    scope_document_id: Mapped[int | None] = mapped_column(
        BigInteger, comment="限定检索文档，范围失效时需用户重新选择"
    )
    scope_limited: Mapped[bool] = mapped_column(
        server_default=false(), comment="最近一次资料问答是否限定范围，原范围删除后仍保留此标记"
    )

    @property
    def scope_lost(self) -> bool:
        return (
            self.scope_limited and self.scope_folder_id is None and self.scope_document_id is None
        )


class ChatMessage(HasId, Created, Base):
    __tablename__ = "chat_messages"
    __table_args__ = (
        CheckConstraint("role IN ('user','assistant')", name="role"),
        CheckConstraint("mode_used IN ('rag','general')", name="mode"),
        Index("ix_chat_messages_session_id_id", "session_id", "id"),
        {"comment": "伴学消息、引用证据与工具调用记录"},
    )

    session_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("chat_sessions.id", ondelete="CASCADE"), comment="所属伴学会话"
    )
    role: Mapped[str] = mapped_column(String(16), comment="消息角色，user 用户或 assistant 助手")
    mode_used: Mapped[str] = mapped_column(String(16), comment="本轮实际使用的问答模式")
    content: Mapped[str] = mapped_column(Text, comment="消息正文")
    cropped_image_path: Mapped[str | None] = mapped_column(Text, comment="框选截图存储路径")
    citations: Mapped[list] = json_array("原文引用列表，包含文档、页码和片段")
    tool_calls: Mapped[list] = json_array("工具调用记录列表")
