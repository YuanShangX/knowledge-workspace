from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Computed,
    Index,
    String,
    Text,
    UniqueConstraint,
    text,
    true,
)
from sqlalchemy.dialects.postgresql import JSONB, TSVECTOR
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base, Created, HasId, Owned, Updated, owned_fk


class Folder(HasId, Owned, Created, Base):
    __tablename__ = "folders"
    __table_args__ = (
        UniqueConstraint("id", "user_id"),
        UniqueConstraint("user_id", "parent_id", "name", postgresql_nulls_not_distinct=True),
        owned_fk("parent_id", "folders", cascade=True),
        CheckConstraint("parent_id <> id", name="not_own_parent"),
        CheckConstraint("btrim(name) <> ''", name="name_not_blank"),
        {"comment": "用户资料的多级文件夹"},
    )

    parent_id: Mapped[int | None] = mapped_column(BigInteger, comment="上级文件夹，根目录下为空")
    name: Mapped[str] = mapped_column(String(255), comment="文件夹名称，同一用户同级唯一")
    sort_order: Mapped[int] = mapped_column(server_default="0", comment="同级显示顺序")


class Document(HasId, Owned, Created, Updated, Base):
    __tablename__ = "documents"
    __table_args__ = (
        UniqueConstraint("id", "user_id"),
        owned_fk("folder_id", "folders", cascade=True),
        CheckConstraint("file_type IN ('pdf','docx','md')", name="file_type"),
        CheckConstraint("file_size >= 0", name="file_size"),
        CheckConstraint("page_count >= 0", name="page_count"),
        CheckConstraint("btrim(file_name) <> ''", name="file_name"),
        CheckConstraint(
            "parse_status IN ('uploaded','parsing','indexing','ready','failed')",
            name="parse_status",
        ),
        Index("ix_documents_user_folder", "user_id", "folder_id"),
        Index("ix_documents_user_file", "user_id", "file_name"),
        {"comment": "上传文档及解析与索引状态"},
    )

    folder_id: Mapped[int | None] = mapped_column(BigInteger, comment="所在文件夹，根目录下为空")
    file_name: Mapped[str] = mapped_column(String(255), comment="原始文件名")
    file_type: Mapped[str] = mapped_column(String(8), comment="文件类型，支持 pdf、docx、md")
    file_size: Mapped[int] = mapped_column(BigInteger, comment="原文件字节数")
    storage_path: Mapped[str] = mapped_column(Text, comment="原始文件存储路径")
    parsed_md_path: Mapped[str | None] = mapped_column(Text, comment="解析后 Markdown 存储路径")
    page_count: Mapped[int | None] = mapped_column(comment="文档页数")
    is_indexed: Mapped[bool] = mapped_column(server_default=true(), comment="是否允许加入资料检索")
    parse_status: Mapped[str] = mapped_column(
        String(16),
        server_default="uploaded",
        comment="处理状态，依次为 uploaded、parsing、indexing、ready，失败为 failed",
    )
    error_msg: Mapped[str | None] = mapped_column(Text, comment="最近一次解析或索引失败的原因")


class Note(HasId, Owned, Created, Updated, Base):
    __tablename__ = "notes"
    __table_args__ = (
        owned_fk("folder_id", "folders", cascade=True),
        owned_fk("document_id", "documents"),
        UniqueConstraint("document_id"),
        CheckConstraint(
            "note_type IN ('general','review_summary','wrong_summary')", name="note_type"
        ),
        Index("ix_notes_user_folder", "user_id", "folder_id"),
        {"comment": "Markdown 笔记、复习总结和错题归纳"},
    )

    folder_id: Mapped[int | None] = mapped_column(BigInteger, comment="所在文件夹，根目录下为空")
    document_id: Mapped[int | None] = mapped_column(
        BigInteger, comment="同步到检索索引的文档 ID，可为空"
    )
    title: Mapped[str] = mapped_column(String(255), comment="笔记标题")
    content_md: Mapped[str] = mapped_column(Text, server_default="", comment="Markdown 笔记正文")
    note_type: Mapped[str] = mapped_column(
        String(24),
        server_default="general",
        comment="笔记类型，general 普通、review_summary 复习、wrong_summary 错题",
    )


class DocumentChunk(HasId, Owned, Created, Base):
    __tablename__ = "document_chunks"
    __table_args__ = (
        owned_fk("document_id", "documents", cascade=True),
        owned_fk("folder_id", "folders"),
        UniqueConstraint("document_id", "chunk_index"),
        CheckConstraint("chunk_index >= 0", name="chunk_index"),
        CheckConstraint("page_no >= 1", name="page_no"),
        Index(
            "idx_chunks_embedding_hnsw",
            "embedding",
            postgresql_using="hnsw",
            postgresql_ops={"embedding": "vector_cosine_ops"},
        ),
        Index("idx_chunks_tsv_gin", "tsv", postgresql_using="gin"),
        Index("idx_chunks_scope", "user_id", "folder_id", "document_id"),
        {"comment": "可追溯到原文页码的文本切片与检索向量"},
    )

    document_id: Mapped[int] = mapped_column(BigInteger, comment="来源文档")
    folder_id: Mapped[int | None] = mapped_column(BigInteger, comment="从来源文档同步的文件夹 ID")
    chunk_index: Mapped[int] = mapped_column(comment="文档内切片序号，从 0 开始")
    page_no: Mapped[int | None] = mapped_column(comment="原文页码，从 1 开始，无固定分页时可为空")
    heading: Mapped[str | None] = mapped_column(Text, comment="章节标题路径")
    content: Mapped[str] = mapped_column(Text, comment="切片原文")
    tsv: Mapped[str] = mapped_column(
        TSVECTOR,
        Computed(
            "to_tsvector('simple', kw_search_text(coalesce(heading, '') || ' ' || content))",
            persisted=True,
        ),
        comment="标题和正文自动生成的全文检索列",
    )
    embedding: Mapped[list[float]] = mapped_column(
        Vector(1024), comment="BGE-M3 1024 维向量，按余弦距离检索"
    )
    # SQLAlchemy 预留了 metadata 属性名，数据库列仍按设计命名为 metadata。
    chunk_metadata: Mapped[dict] = mapped_column(
        "metadata", JSONB, server_default=text("'{}'::jsonb"), comment="切片扩展元数据"
    )
