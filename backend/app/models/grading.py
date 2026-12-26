from sqlalchemy import (
    REAL,
    BigInteger,
    CheckConstraint,
    Computed,
    Index,
    String,
    Text,
    UniqueConstraint,
    false,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base, Created, HasId, Owned, json_array, owned_fk


class HomeworkSubmission(HasId, Owned, Created, Base):
    __tablename__ = "homework_submissions"
    __table_args__ = (
        UniqueConstraint("id", "user_id"),
        CheckConstraint("status IN ('pending','grading','completed','failed')", name="status"),
        CheckConstraint("wrong_count BETWEEN 0 AND total_questions", name="counts"),
        CheckConstraint("processed_pages >= 0", name="processed_pages"),
        CheckConstraint("jsonb_typeof(files) = 'array'", name="files"),
        Index("ix_homework_user_created", "user_id", "created_at"),
        {"comment": "隔离式视觉批改任务"},
    )

    title: Mapped[str] = mapped_column(String(255), comment="作业标题")
    subject: Mapped[str | None] = mapped_column(String(128), comment="作业科目")
    grading_thread_id: Mapped[str] = mapped_column(
        String(128),
        Computed("'grading:' || id::text", persisted=True),
        unique=True,
        comment="数据库生成的独立批改线程 ID，格式为 grading 加冒号和批次 ID",
    )
    files: Mapped[list[dict]] = json_array("上传的作业图片或 PDF 文件列表")
    status: Mapped[str] = mapped_column(
        String(16),
        server_default="pending",
        comment="批改状态，pending、grading、completed 或 failed",
    )
    total_questions: Mapped[int] = mapped_column(server_default="0", comment="本批次题目总数")
    wrong_count: Mapped[int] = mapped_column(server_default="0", comment="本批次错题数")
    processed_pages: Mapped[int] = mapped_column(
        server_default="0", comment="已校验并保存的作业页数"
    )
    overall_comment: Mapped[str | None] = mapped_column(Text, comment="整体评价")


# Validate the JSON values themselves. JSON null, strings and booleans must not pass as numbers.
BBOX_VALID = """
CASE WHEN jsonb_typeof(bbox) = 'array' THEN
    jsonb_array_length(bbox) = 4
    AND jsonb_typeof(bbox->0) = 'number' AND jsonb_typeof(bbox->1) = 'number'
    AND jsonb_typeof(bbox->2) = 'number' AND jsonb_typeof(bbox->3) = 'number'
    AND bbox->0 >= '0'::jsonb AND bbox->1 >= '0'::jsonb
    AND bbox->2 <= '1'::jsonb AND bbox->3 <= '1'::jsonb
    AND bbox->0 < bbox->2 AND bbox->1 < bbox->3
ELSE false END
"""


class HomeworkGradingItem(HasId, Owned, Created, Base):
    __tablename__ = "homework_grading_items"
    __table_args__ = (
        owned_fk("submission_id", "homework_submissions", cascade=True),
        owned_fk("knowledge_point_id", "knowledge_points"),
        CheckConstraint("file_index >= 0 AND page_no >= 1", name="location"),
        CheckConstraint("judgment IN ('correct','wrong','partial')", name="judgment"),
        CheckConstraint("confidence BETWEEN 0 AND 1", name="confidence"),
        CheckConstraint(BBOX_VALID, name="normalized_bbox"),
        Index("ix_grading_items_submission_page", "submission_id", "file_index", "page_no"),
        Index("ix_grading_items_user_point", "user_id", "knowledge_point_id"),
        {"comment": "作业逐题判分、圈错坐标与解析"},
    )

    submission_id: Mapped[int] = mapped_column(BigInteger, comment="所属批改批次")
    file_index: Mapped[int] = mapped_column(server_default="0", comment="批次内文件序号，从 0 开始")
    page_no: Mapped[int] = mapped_column(server_default="1", comment="原始文件页码，从 1 开始")
    question_no: Mapped[str | None] = mapped_column(String(32), comment="题号或小题号")
    judgment: Mapped[str] = mapped_column(
        String(16), comment="判分结论，correct 正确、wrong 错误、partial 部分正确"
    )
    bbox: Mapped[list[float]] = mapped_column(
        JSONB, comment="原图归一化坐标 [x0,y0,x1,y1]，范围 0 至 1"
    )
    confidence: Mapped[float] = mapped_column(
        REAL, server_default="1.0", comment="模型置信度，范围 0 至 1"
    )
    needs_review: Mapped[bool] = mapped_column(server_default=false(), comment="是否需要人工复核")
    error_type: Mapped[str | None] = mapped_column(String(64), comment="错因分类")
    short_comment: Mapped[str | None] = mapped_column(String(255), comment="原图标注旁的简短批注")
    detailed_explanation: Mapped[str | None] = mapped_column(Text, comment="逐题详细解析")
    ocr_question_text: Mapped[str | None] = mapped_column(Text, comment="识别的题干")
    student_answer_text: Mapped[str | None] = mapped_column(Text, comment="识别的学生答案")
    reference_answer: Mapped[str | None] = mapped_column(Text, comment="批改参考答案")
    knowledge_point_id: Mapped[int | None] = mapped_column(BigInteger, comment="关联知识点")
    saved_to_wrong_book: Mapped[bool] = mapped_column(
        server_default=false(), comment="是否已写入错题本"
    )
