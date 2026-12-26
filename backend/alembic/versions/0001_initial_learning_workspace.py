"""initial learning workspace

Revision ID: 0001
Revises:
Create Date: 2026-12-26 00:33:12.329237
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from pgvector.sqlalchemy import Vector
from sqlalchemy.dialects import postgresql

revision: str = "0001"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # The administrator normally preinstalls this in the project database.
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.create_table(
        "exam_infos",
        sa.Column("exam_code", sa.String(length=64), nullable=False),
        sa.Column("exam_name", sa.String(length=128), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column(
            "subjects",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "timeline",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column("next_exam_date", sa.Date(), nullable=True),
        sa.Column(
            "official_links",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_exam_infos")),
        sa.UniqueConstraint("exam_code", name=op.f("uq_exam_infos_exam_code")),
    )
    op.create_index("ix_exam_infos_date", "exam_infos", ["next_exam_date"], unique=False)
    op.create_table(
        "grad_school_infos",
        sa.Column("school_name", sa.String(length=128), nullable=False),
        sa.Column("college_name", sa.String(length=128), nullable=True),
        sa.Column("major_code", sa.String(length=32), nullable=True),
        sa.Column("major_name", sa.String(length=128), nullable=False),
        sa.Column(
            "exam_subjects",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column("year", sa.Integer(), nullable=False),
        sa.Column("enroll_count", sa.Integer(), nullable=True),
        sa.Column("retest_score_line", sa.String(length=255), nullable=True),
        sa.Column("min_admit_score", sa.Numeric(precision=7, scale=2), nullable=True),
        sa.Column("avg_admit_score", sa.Numeric(precision=7, scale=2), nullable=True),
        sa.Column("ratio_note", sa.String(length=255), nullable=True),
        sa.Column("source_url", sa.Text(), nullable=True),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("enroll_count >= 0", name=op.f("ck_grad_school_infos_enrollment")),
        sa.CheckConstraint("year BETWEEN 1000 AND 9999", name=op.f("ck_grad_school_infos_year")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_grad_school_infos")),
    )
    op.create_index(
        "ix_grad_school_major_year",
        "grad_school_infos",
        ["school_name", "major_code", "year"],
        unique=False,
    )
    op.create_table(
        "users",
        sa.Column("username", sa.String(length=64), nullable=False),
        sa.Column("email", sa.String(length=254), nullable=True),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("btrim(username) <> ''", name=op.f("ck_users_username_not_blank")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_users")),
        sa.UniqueConstraint("email", name=op.f("uq_users_email")),
        sa.UniqueConstraint("username", name=op.f("uq_users_username")),
    )
    op.create_table(
        "exam_papers",
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("subject", sa.String(length=128), nullable=True),
        sa.Column(
            "items",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "total_score", sa.Numeric(precision=9, scale=2), server_default="0", nullable=False
        ),
        sa.Column("obtained_score", sa.Numeric(precision=9, scale=2), nullable=True),
        sa.Column("status", sa.String(length=16), server_default="draft", nullable=False),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("jsonb_typeof(items) = 'array'", name=op.f("ck_exam_papers_items")),
        sa.CheckConstraint("status IN ('draft','completed')", name=op.f("ck_exam_papers_status")),
        sa.CheckConstraint(
            "total_score >= 0 AND obtained_score BETWEEN 0 AND total_score",
            name=op.f("ck_exam_papers_scores"),
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_exam_papers_user_id_users"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_exam_papers")),
        sa.UniqueConstraint("id", "user_id", name=op.f("uq_exam_papers_id_user_id")),
    )
    op.create_index(
        "ix_exam_papers_user_created", "exam_papers", ["user_id", "created_at"], unique=False
    )
    op.create_table(
        "folders",
        sa.Column("parent_id", sa.BigInteger(), nullable=True),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("sort_order", sa.Integer(), server_default="0", nullable=False),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("btrim(name) <> ''", name=op.f("ck_folders_name_not_blank")),
        sa.CheckConstraint("parent_id <> id", name=op.f("ck_folders_not_own_parent")),
        sa.ForeignKeyConstraint(
            ["parent_id", "user_id"],
            ["folders.id", "folders.user_id"],
            name=op.f("fk_folders_parent_id_folders"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_folders_user_id_users"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_folders")),
        sa.UniqueConstraint("id", "user_id", name=op.f("uq_folders_id_user_id")),
        sa.UniqueConstraint(
            "user_id",
            "parent_id",
            "name",
            name=op.f("uq_folders_user_id_parent_id_name"),
            postgresql_nulls_not_distinct=True,
        ),
    )
    op.create_table(
        "homework_submissions",
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("subject", sa.String(length=128), nullable=True),
        sa.Column(
            "grading_thread_id",
            sa.String(length=128),
            sa.Computed("'grading:' || id::text", persisted=True),
            nullable=False,
        ),
        sa.Column(
            "files",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column("status", sa.String(length=16), server_default="pending", nullable=False),
        sa.Column("total_questions", sa.Integer(), server_default="0", nullable=False),
        sa.Column("wrong_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("overall_comment", sa.Text(), nullable=True),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "jsonb_typeof(files) = 'array'", name=op.f("ck_homework_submissions_files")
        ),
        sa.CheckConstraint(
            "status IN ('pending','grading','completed','failed')",
            name=op.f("ck_homework_submissions_status"),
        ),
        sa.CheckConstraint(
            "wrong_count BETWEEN 0 AND total_questions", name=op.f("ck_homework_submissions_counts")
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_homework_submissions_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_homework_submissions")),
        sa.UniqueConstraint(
            "grading_thread_id", name=op.f("uq_homework_submissions_grading_thread_id")
        ),
        sa.UniqueConstraint("id", "user_id", name=op.f("uq_homework_submissions_id_user_id")),
    )
    op.create_index(
        "ix_homework_user_created", "homework_submissions", ["user_id", "created_at"], unique=False
    )
    op.create_table(
        "study_plans",
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("plan_scope", sa.String(length=16), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=False),
        sa.Column(
            "input_snapshot",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column("content_md", sa.Text(), server_default="", nullable=False),
        sa.Column(
            "completion_rate", sa.Numeric(precision=5, scale=2), server_default="0", nullable=False
        ),
        sa.Column("status", sa.String(length=16), server_default="active", nullable=False),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "plan_scope IN ('daily','weekly','stage')", name=op.f("ck_study_plans_scope")
        ),
        sa.CheckConstraint("status IN ('active','archived')", name=op.f("ck_study_plans_status")),
        sa.CheckConstraint(
            "completion_rate BETWEEN 0 AND 100", name=op.f("ck_study_plans_completion")
        ),
        sa.CheckConstraint("end_date >= start_date", name=op.f("ck_study_plans_date_order")),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_study_plans_user_id_users"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_study_plans")),
        sa.UniqueConstraint("id", "user_id", name=op.f("uq_study_plans_id_user_id")),
    )
    op.create_index(
        "ix_study_plans_user_status",
        "study_plans",
        ["user_id", "status", "start_date"],
        unique=False,
    )
    op.create_table(
        "user_profiles",
        sa.Column("user_id", sa.BigInteger(), autoincrement=False, nullable=False),
        sa.Column("target_exam_type", sa.String(length=64), nullable=True),
        sa.Column("target_exam_date", sa.Date(), nullable=True),
        sa.Column(
            "target_subjects",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column("preferred_style", sa.String(length=128), nullable=True),
        sa.Column("daily_study_minutes", sa.Integer(), nullable=True),
        sa.Column("agent_memory_notes", sa.Text(), nullable=True),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "jsonb_typeof(target_subjects) = 'array'", name=op.f("ck_user_profiles_subjects_array")
        ),
        sa.CheckConstraint(
            "daily_study_minutes BETWEEN 0 AND 1440", name=op.f("ck_user_profiles_study_minutes")
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_user_profiles_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("user_id", name=op.f("pk_user_profiles")),
    )
    op.create_table(
        "documents",
        sa.Column("folder_id", sa.BigInteger(), nullable=True),
        sa.Column("file_name", sa.String(length=255), nullable=False),
        sa.Column("file_type", sa.String(length=8), nullable=False),
        sa.Column("file_size", sa.BigInteger(), nullable=False),
        sa.Column("storage_path", sa.Text(), nullable=False),
        sa.Column("parsed_md_path", sa.Text(), nullable=True),
        sa.Column("page_count", sa.Integer(), nullable=True),
        sa.Column("is_indexed", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("parse_status", sa.String(length=16), server_default="uploaded", nullable=False),
        sa.Column("error_msg", sa.Text(), nullable=True),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("btrim(file_name) <> ''", name=op.f("ck_documents_file_name")),
        sa.CheckConstraint("file_type IN ('pdf','docx','md')", name=op.f("ck_documents_file_type")),
        sa.CheckConstraint(
            "parse_status IN ('uploaded','parsing','indexing','ready','failed')",
            name=op.f("ck_documents_parse_status"),
        ),
        sa.CheckConstraint("file_size >= 0", name=op.f("ck_documents_file_size")),
        sa.CheckConstraint("page_count >= 0", name=op.f("ck_documents_page_count")),
        sa.ForeignKeyConstraint(
            ["folder_id", "user_id"],
            ["folders.id", "folders.user_id"],
            name=op.f("fk_documents_folder_id_folders"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_documents_user_id_users"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_documents")),
        sa.UniqueConstraint("id", "user_id", name=op.f("uq_documents_id_user_id")),
    )
    op.create_index("ix_documents_user_file", "documents", ["user_id", "file_name"], unique=False)
    op.create_index("ix_documents_user_folder", "documents", ["user_id", "folder_id"], unique=False)
    op.create_table(
        "knowledge_points",
        sa.Column("folder_id", sa.BigInteger(), nullable=True),
        sa.Column("parent_id", sa.BigInteger(), nullable=True),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("subject", sa.String(length=128), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column(
            "related_doc_ids",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.CheckConstraint("btrim(name) <> ''", name=op.f("ck_knowledge_points_name_not_blank")),
        sa.CheckConstraint(
            "jsonb_typeof(related_doc_ids) = 'array'",
            name=op.f("ck_knowledge_points_related_doc_ids"),
        ),
        sa.CheckConstraint("parent_id <> id", name=op.f("ck_knowledge_points_not_own_parent")),
        sa.ForeignKeyConstraint(
            ["folder_id", "user_id"],
            ["folders.id", "folders.user_id"],
            name=op.f("fk_knowledge_points_folder_id_folders"),
            ondelete="SET NULL (folder_id)",
        ),
        sa.ForeignKeyConstraint(
            ["parent_id", "user_id"],
            ["knowledge_points.id", "knowledge_points.user_id"],
            name=op.f("fk_knowledge_points_parent_id_knowledge_points"),
            ondelete="SET NULL (parent_id)",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_knowledge_points_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_knowledge_points")),
        sa.UniqueConstraint("id", "user_id", name=op.f("uq_knowledge_points_id_user_id")),
    )
    op.create_index(
        "ix_knowledge_points_user_folder",
        "knowledge_points",
        ["user_id", "folder_id"],
        unique=False,
    )
    op.create_index(
        "ix_knowledge_points_user_parent",
        "knowledge_points",
        ["user_id", "parent_id"],
        unique=False,
    )
    op.create_table(
        "chat_sessions",
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("thread_id", sa.String(length=128), nullable=False),
        sa.Column("default_mode", sa.String(length=16), server_default="rag", nullable=False),
        sa.Column("scope_folder_id", sa.BigInteger(), nullable=True),
        sa.Column("scope_document_id", sa.BigInteger(), nullable=True),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "btrim(thread_id) <> '' AND left(thread_id, 8) <> 'grading:'",
            name=op.f("ck_chat_sessions_study_thread"),
        ),
        sa.CheckConstraint(
            "default_mode IN ('rag','general')", name=op.f("ck_chat_sessions_default_mode")
        ),
        sa.CheckConstraint(
            "scope_folder_id IS NULL OR scope_document_id IS NULL",
            name=op.f("ck_chat_sessions_one_scope"),
        ),
        sa.ForeignKeyConstraint(
            ["scope_document_id", "user_id"],
            ["documents.id", "documents.user_id"],
            name=op.f("fk_chat_sessions_scope_document_id_documents"),
            ondelete="SET NULL (scope_document_id)",
        ),
        sa.ForeignKeyConstraint(
            ["scope_folder_id", "user_id"],
            ["folders.id", "folders.user_id"],
            name=op.f("fk_chat_sessions_scope_folder_id_folders"),
            ondelete="SET NULL (scope_folder_id)",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_chat_sessions_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_chat_sessions")),
        sa.UniqueConstraint("thread_id", name=op.f("uq_chat_sessions_thread_id")),
    )
    op.create_index(
        "ix_chat_sessions_user_updated", "chat_sessions", ["user_id", "updated_at"], unique=False
    )
    op.create_table(
        "document_chunks",
        sa.Column("document_id", sa.BigInteger(), nullable=False),
        sa.Column("folder_id", sa.BigInteger(), nullable=True),
        sa.Column("chunk_index", sa.Integer(), nullable=False),
        sa.Column("page_no", sa.Integer(), nullable=True),
        sa.Column("heading", sa.Text(), nullable=True),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column(
            "tsv",
            postgresql.TSVECTOR(),
            sa.Computed(
                "to_tsvector('simple', coalesce(heading, '') || ' ' || content)", persisted=True
            ),
            nullable=False,
        ),
        sa.Column("embedding", Vector(1024), nullable=False),
        sa.Column(
            "metadata",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("chunk_index >= 0", name=op.f("ck_document_chunks_chunk_index")),
        sa.CheckConstraint("page_no >= 1", name=op.f("ck_document_chunks_page_no")),
        sa.ForeignKeyConstraint(
            ["document_id", "user_id"],
            ["documents.id", "documents.user_id"],
            name=op.f("fk_document_chunks_document_id_documents"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["folder_id", "user_id"],
            ["folders.id", "folders.user_id"],
            name=op.f("fk_document_chunks_folder_id_folders"),
            ondelete="SET NULL (folder_id)",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_document_chunks_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_document_chunks")),
        sa.UniqueConstraint(
            "document_id", "chunk_index", name=op.f("uq_document_chunks_document_id_chunk_index")
        ),
    )
    op.create_index(
        "idx_chunks_embedding_hnsw",
        "document_chunks",
        ["embedding"],
        unique=False,
        postgresql_using="hnsw",
        postgresql_ops={"embedding": "vector_cosine_ops"},
    )
    op.create_index(
        "idx_chunks_scope", "document_chunks", ["user_id", "folder_id", "document_id"], unique=False
    )
    op.create_index(
        "idx_chunks_tsv_gin", "document_chunks", ["tsv"], unique=False, postgresql_using="gin"
    )
    op.create_table(
        "homework_grading_items",
        sa.Column("submission_id", sa.BigInteger(), nullable=False),
        sa.Column("file_index", sa.Integer(), server_default="0", nullable=False),
        sa.Column("page_no", sa.Integer(), server_default="1", nullable=False),
        sa.Column("question_no", sa.String(length=32), nullable=True),
        sa.Column("judgment", sa.String(length=16), nullable=False),
        sa.Column("bbox", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("confidence", sa.REAL(), server_default="1.0", nullable=False),
        sa.Column("needs_review", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("error_type", sa.String(length=64), nullable=True),
        sa.Column("short_comment", sa.String(length=255), nullable=True),
        sa.Column("detailed_explanation", sa.Text(), nullable=True),
        sa.Column("ocr_question_text", sa.Text(), nullable=True),
        sa.Column("student_answer_text", sa.Text(), nullable=True),
        sa.Column("knowledge_point_id", sa.BigInteger(), nullable=True),
        sa.Column(
            "saved_to_wrong_book", sa.Boolean(), server_default=sa.text("false"), nullable=False
        ),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "\nCASE WHEN jsonb_typeof(bbox) = 'array' THEN\n    jsonb_array_length(bbox) = 4\n    AND jsonb_typeof(bbox->0) = 'number' AND jsonb_typeof(bbox->1) = 'number'\n    AND jsonb_typeof(bbox->2) = 'number' AND jsonb_typeof(bbox->3) = 'number'\n    AND bbox->0 >= '0'::jsonb AND bbox->1 >= '0'::jsonb\n    AND bbox->2 <= '1'::jsonb AND bbox->3 <= '1'::jsonb\n    AND bbox->0 < bbox->2 AND bbox->1 < bbox->3\nELSE false END\n",
            name=op.f("ck_homework_grading_items_normalized_bbox"),
        ),
        sa.CheckConstraint(
            "judgment IN ('correct','wrong','partial')",
            name=op.f("ck_homework_grading_items_judgment"),
        ),
        sa.CheckConstraint(
            "confidence BETWEEN 0 AND 1", name=op.f("ck_homework_grading_items_confidence")
        ),
        sa.CheckConstraint(
            "file_index >= 0 AND page_no >= 1", name=op.f("ck_homework_grading_items_location")
        ),
        sa.ForeignKeyConstraint(
            ["knowledge_point_id", "user_id"],
            ["knowledge_points.id", "knowledge_points.user_id"],
            name=op.f("fk_homework_grading_items_knowledge_point_id_knowledge_points"),
            ondelete="SET NULL (knowledge_point_id)",
        ),
        sa.ForeignKeyConstraint(
            ["submission_id", "user_id"],
            ["homework_submissions.id", "homework_submissions.user_id"],
            name=op.f("fk_homework_grading_items_submission_id_homework_submissions"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_homework_grading_items_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_homework_grading_items")),
    )
    op.create_index(
        "ix_grading_items_submission_page",
        "homework_grading_items",
        ["submission_id", "file_index", "page_no"],
        unique=False,
    )
    op.create_index(
        "ix_grading_items_user_point",
        "homework_grading_items",
        ["user_id", "knowledge_point_id"],
        unique=False,
    )
    op.create_table(
        "notes",
        sa.Column("folder_id", sa.BigInteger(), nullable=True),
        sa.Column("document_id", sa.BigInteger(), nullable=True),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("content_md", sa.Text(), server_default="", nullable=False),
        sa.Column("note_type", sa.String(length=24), server_default="general", nullable=False),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "note_type IN ('general','review_summary','wrong_summary')",
            name=op.f("ck_notes_note_type"),
        ),
        sa.ForeignKeyConstraint(
            ["document_id", "user_id"],
            ["documents.id", "documents.user_id"],
            name=op.f("fk_notes_document_id_documents"),
            ondelete="SET NULL (document_id)",
        ),
        sa.ForeignKeyConstraint(
            ["folder_id", "user_id"],
            ["folders.id", "folders.user_id"],
            name=op.f("fk_notes_folder_id_folders"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_notes_user_id_users"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_notes")),
        sa.UniqueConstraint("document_id", name=op.f("uq_notes_document_id")),
    )
    op.create_index("ix_notes_user_folder", "notes", ["user_id", "folder_id"], unique=False)
    op.create_table(
        "pdf_highlights",
        sa.Column("document_id", sa.BigInteger(), nullable=False),
        sa.Column("page_no", sa.Integer(), nullable=False),
        sa.Column("selected_text", sa.Text(), nullable=False),
        sa.Column(
            "rects",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column("color", sa.String(length=32), nullable=True),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "jsonb_typeof(rects) = 'array'", name=op.f("ck_pdf_highlights_rects_array")
        ),
        sa.CheckConstraint("page_no >= 1", name=op.f("ck_pdf_highlights_page_no")),
        sa.ForeignKeyConstraint(
            ["document_id", "user_id"],
            ["documents.id", "documents.user_id"],
            name=op.f("fk_pdf_highlights_document_id_documents"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_pdf_highlights_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_pdf_highlights")),
    )
    op.create_index(
        "ix_highlights_user_doc_page",
        "pdf_highlights",
        ["user_id", "document_id", "page_no"],
        unique=False,
    )
    op.create_table(
        "questions",
        sa.Column("knowledge_point_id", sa.BigInteger(), nullable=True),
        sa.Column("question_type", sa.String(length=16), nullable=False),
        sa.Column("difficulty", sa.String(length=16), nullable=False),
        sa.Column("stem_md", sa.Text(), nullable=False),
        sa.Column(
            "options",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column("correct_answer", sa.Text(), nullable=False),
        sa.Column("explanation_md", sa.Text(), nullable=True),
        sa.Column("source_type", sa.String(length=16), server_default="ai_gen", nullable=False),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "difficulty IN ('easy','medium','hard')", name=op.f("ck_questions_difficulty")
        ),
        sa.CheckConstraint(
            "question_type IN ('single','multiple','judge','short','calc')",
            name=op.f("ck_questions_question_type"),
        ),
        sa.CheckConstraint(
            "source_type IN ('ai_gen','homework')", name=op.f("ck_questions_source")
        ),
        sa.ForeignKeyConstraint(
            ["knowledge_point_id", "user_id"],
            ["knowledge_points.id", "knowledge_points.user_id"],
            name=op.f("fk_questions_knowledge_point_id_knowledge_points"),
            ondelete="SET NULL (knowledge_point_id)",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_questions_user_id_users"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_questions")),
        sa.UniqueConstraint("id", "user_id", name=op.f("uq_questions_id_user_id")),
    )
    op.create_index(
        "ix_questions_user_point", "questions", ["user_id", "knowledge_point_id"], unique=False
    )
    op.create_table(
        "study_tasks",
        sa.Column("plan_id", sa.BigInteger(), nullable=True),
        sa.Column("knowledge_point_id", sa.BigInteger(), nullable=True),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("scheduled_date", sa.Date(), nullable=False),
        sa.Column("estimated_minutes", sa.Integer(), nullable=True),
        sa.Column("status", sa.String(length=16), server_default="todo", nullable=False),
        sa.Column("created_by", sa.String(length=16), server_default="user", nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.CheckConstraint(
            "created_by IN ('user','plan','agent')", name=op.f("ck_study_tasks_created_by")
        ),
        sa.CheckConstraint(
            "status IN ('todo','in_progress','done')", name=op.f("ck_study_tasks_status")
        ),
        sa.CheckConstraint("estimated_minutes >= 0", name=op.f("ck_study_tasks_estimate")),
        sa.ForeignKeyConstraint(
            ["knowledge_point_id", "user_id"],
            ["knowledge_points.id", "knowledge_points.user_id"],
            name=op.f("fk_study_tasks_knowledge_point_id_knowledge_points"),
            ondelete="SET NULL (knowledge_point_id)",
        ),
        sa.ForeignKeyConstraint(
            ["plan_id", "user_id"],
            ["study_plans.id", "study_plans.user_id"],
            name=op.f("fk_study_tasks_plan_id_study_plans"),
            ondelete="SET NULL (plan_id)",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_study_tasks_user_id_users"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_study_tasks")),
        sa.UniqueConstraint("id", "user_id", name=op.f("uq_study_tasks_id_user_id")),
    )
    op.create_index("ix_study_tasks_plan", "study_tasks", ["plan_id"], unique=False)
    op.create_index(
        "ix_study_tasks_user_day_status",
        "study_tasks",
        ["user_id", "scheduled_date", "status"],
        unique=False,
    )
    op.create_table(
        "user_knowledge_states",
        sa.Column("knowledge_point_id", sa.BigInteger(), nullable=False),
        sa.Column(
            "mastery_score", sa.Numeric(precision=5, scale=2), server_default="0", nullable=False
        ),
        sa.Column("practice_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("wrong_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("last_studied_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ai_evaluation", sa.Text(), nullable=True),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.CheckConstraint(
            "mastery_score BETWEEN 0 AND 100", name=op.f("ck_user_knowledge_states_mastery")
        ),
        sa.CheckConstraint(
            "practice_count >= 0 AND wrong_count >= 0", name=op.f("ck_user_knowledge_states_counts")
        ),
        sa.ForeignKeyConstraint(
            ["knowledge_point_id", "user_id"],
            ["knowledge_points.id", "knowledge_points.user_id"],
            name=op.f("fk_user_knowledge_states_knowledge_point_id_knowledge_points"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_user_knowledge_states_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_user_knowledge_states")),
        sa.UniqueConstraint(
            "knowledge_point_id", name=op.f("uq_user_knowledge_states_knowledge_point_id")
        ),
    )
    op.create_index(
        "ix_knowledge_states_user_mastery",
        "user_knowledge_states",
        ["user_id", "mastery_score"],
        unique=False,
    )
    op.create_table(
        "chat_messages",
        sa.Column("session_id", sa.BigInteger(), nullable=False),
        sa.Column("role", sa.String(length=16), nullable=False),
        sa.Column("mode_used", sa.String(length=16), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("cropped_image_path", sa.Text(), nullable=True),
        sa.Column(
            "citations",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "tool_calls",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("mode_used IN ('rag','general')", name=op.f("ck_chat_messages_mode")),
        sa.CheckConstraint("role IN ('user','assistant')", name=op.f("ck_chat_messages_role")),
        sa.ForeignKeyConstraint(
            ["session_id"],
            ["chat_sessions.id"],
            name=op.f("fk_chat_messages_session_id_chat_sessions"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_chat_messages")),
    )
    op.create_index(
        "ix_chat_messages_session_id_id", "chat_messages", ["session_id", "id"], unique=False
    )
    op.create_table(
        "focus_sessions",
        sa.Column("task_id", sa.BigInteger(), nullable=True),
        sa.Column("planned_minutes", sa.Integer(), nullable=False),
        sa.Column("actual_seconds", sa.Integer(), server_default="0", nullable=False),
        sa.Column("status", sa.String(length=16), server_default="running", nullable=False),
        sa.Column(
            "started_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.CheckConstraint(
            "(status = 'running') = (ended_at IS NULL)", name=op.f("ck_focus_sessions_end_state")
        ),
        sa.CheckConstraint(
            "status IN ('running','completed','aborted')", name=op.f("ck_focus_sessions_status")
        ),
        sa.CheckConstraint("ended_at >= started_at", name=op.f("ck_focus_sessions_time_order")),
        sa.CheckConstraint(
            "planned_minutes > 0 AND actual_seconds >= 0", name=op.f("ck_focus_sessions_duration")
        ),
        sa.ForeignKeyConstraint(
            ["task_id", "user_id"],
            ["study_tasks.id", "study_tasks.user_id"],
            name=op.f("fk_focus_sessions_task_id_study_tasks"),
            ondelete="SET NULL (task_id)",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_focus_sessions_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_focus_sessions")),
    )
    op.create_index(
        "ix_focus_sessions_user_time", "focus_sessions", ["user_id", "started_at"], unique=False
    )
    op.create_index(
        "uq_focus_sessions_running_user",
        "focus_sessions",
        ["user_id"],
        unique=True,
        postgresql_where=sa.text("status = 'running'"),
    )
    op.create_table(
        "question_attempts",
        sa.Column("question_id", sa.BigInteger(), nullable=False),
        sa.Column("paper_id", sa.BigInteger(), nullable=True),
        sa.Column("user_answer", sa.Text(), nullable=False),
        sa.Column("is_correct", sa.Boolean(), nullable=True),
        sa.Column("score_awarded", sa.Numeric(precision=9, scale=2), nullable=True),
        sa.Column("ai_feedback", sa.Text(), nullable=True),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("score_awarded >= 0", name=op.f("ck_question_attempts_score")),
        sa.ForeignKeyConstraint(
            ["paper_id", "user_id"],
            ["exam_papers.id", "exam_papers.user_id"],
            name=op.f("fk_question_attempts_paper_id_exam_papers"),
            ondelete="SET NULL (paper_id)",
        ),
        sa.ForeignKeyConstraint(
            ["question_id", "user_id"],
            ["questions.id", "questions.user_id"],
            name=op.f("fk_question_attempts_question_id_questions"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_question_attempts_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_question_attempts")),
    )
    op.create_index(
        "ix_attempts_user_paper", "question_attempts", ["user_id", "paper_id"], unique=False
    )
    op.create_index(
        "ix_attempts_user_question",
        "question_attempts",
        ["user_id", "question_id", "created_at"],
        unique=False,
    )
    op.create_table(
        "wrong_questions",
        sa.Column("question_id", sa.BigInteger(), nullable=True),
        sa.Column("knowledge_point_id", sa.BigInteger(), nullable=True),
        sa.Column("question_snapshot", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("user_wrong_answer", sa.Text(), nullable=True),
        sa.Column("error_type", sa.String(length=64), nullable=True),
        sa.Column("wrong_count", sa.Integer(), server_default="1", nullable=False),
        sa.Column("review_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("is_mastered", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column(
            "last_wrong_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.CheckConstraint(
            "jsonb_typeof(question_snapshot) = 'object'", name=op.f("ck_wrong_questions_snapshot")
        ),
        sa.CheckConstraint(
            "wrong_count >= 1 AND review_count >= 0", name=op.f("ck_wrong_questions_counts")
        ),
        sa.ForeignKeyConstraint(
            ["knowledge_point_id", "user_id"],
            ["knowledge_points.id", "knowledge_points.user_id"],
            name=op.f("fk_wrong_questions_knowledge_point_id_knowledge_points"),
            ondelete="SET NULL (knowledge_point_id)",
        ),
        sa.ForeignKeyConstraint(
            ["question_id", "user_id"],
            ["questions.id", "questions.user_id"],
            name=op.f("fk_wrong_questions_question_id_questions"),
            ondelete="SET NULL (question_id)",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_wrong_questions_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_wrong_questions")),
    )
    op.create_index(
        "ix_wrong_questions_user_mastered_time",
        "wrong_questions",
        ["user_id", "is_mastered", "last_wrong_at"],
        unique=False,
    )
    op.create_index(
        "ix_wrong_questions_user_point",
        "wrong_questions",
        ["user_id", "knowledge_point_id"],
        unique=False,
    )
    op.create_index(
        "uq_wrong_questions_user_question",
        "wrong_questions",
        ["user_id", "question_id"],
        unique=True,
        postgresql_where=sa.text("question_id IS NOT NULL"),
    )


def downgrade() -> None:
    # The vector extension may be shared with other schemas. Leave it installed.
    op.drop_index(
        "uq_wrong_questions_user_question",
        table_name="wrong_questions",
        postgresql_where=sa.text("question_id IS NOT NULL"),
    )
    op.drop_index("ix_wrong_questions_user_point", table_name="wrong_questions")
    op.drop_index("ix_wrong_questions_user_mastered_time", table_name="wrong_questions")
    op.drop_table("wrong_questions")
    op.drop_index("ix_attempts_user_question", table_name="question_attempts")
    op.drop_index("ix_attempts_user_paper", table_name="question_attempts")
    op.drop_table("question_attempts")
    op.drop_index(
        "uq_focus_sessions_running_user",
        table_name="focus_sessions",
        postgresql_where=sa.text("status = 'running'"),
    )
    op.drop_index("ix_focus_sessions_user_time", table_name="focus_sessions")
    op.drop_table("focus_sessions")
    op.drop_index("ix_chat_messages_session_id_id", table_name="chat_messages")
    op.drop_table("chat_messages")
    op.drop_index("ix_knowledge_states_user_mastery", table_name="user_knowledge_states")
    op.drop_table("user_knowledge_states")
    op.drop_index("ix_study_tasks_user_day_status", table_name="study_tasks")
    op.drop_index("ix_study_tasks_plan", table_name="study_tasks")
    op.drop_table("study_tasks")
    op.drop_index("ix_questions_user_point", table_name="questions")
    op.drop_table("questions")
    op.drop_index("ix_highlights_user_doc_page", table_name="pdf_highlights")
    op.drop_table("pdf_highlights")
    op.drop_index("ix_notes_user_folder", table_name="notes")
    op.drop_table("notes")
    op.drop_index("ix_grading_items_user_point", table_name="homework_grading_items")
    op.drop_index("ix_grading_items_submission_page", table_name="homework_grading_items")
    op.drop_table("homework_grading_items")
    op.drop_index("idx_chunks_tsv_gin", table_name="document_chunks", postgresql_using="gin")
    op.drop_index("idx_chunks_scope", table_name="document_chunks")
    op.drop_index(
        "idx_chunks_embedding_hnsw",
        table_name="document_chunks",
        postgresql_using="hnsw",
        postgresql_ops={"embedding": "vector_cosine_ops"},
    )
    op.drop_table("document_chunks")
    op.drop_index("ix_chat_sessions_user_updated", table_name="chat_sessions")
    op.drop_table("chat_sessions")
    op.drop_index("ix_knowledge_points_user_parent", table_name="knowledge_points")
    op.drop_index("ix_knowledge_points_user_folder", table_name="knowledge_points")
    op.drop_table("knowledge_points")
    op.drop_index("ix_documents_user_folder", table_name="documents")
    op.drop_index("ix_documents_user_file", table_name="documents")
    op.drop_table("documents")
    op.drop_table("user_profiles")
    op.drop_index("ix_study_plans_user_status", table_name="study_plans")
    op.drop_table("study_plans")
    op.drop_index("ix_homework_user_created", table_name="homework_submissions")
    op.drop_table("homework_submissions")
    op.drop_table("folders")
    op.drop_index("ix_exam_papers_user_created", table_name="exam_papers")
    op.drop_table("exam_papers")
    op.drop_table("users")
    op.drop_index("ix_grad_school_major_year", table_name="grad_school_infos")
    op.drop_table("grad_school_infos")
    op.drop_index("ix_exam_infos_date", table_name="exam_infos")
    op.drop_table("exam_infos")
