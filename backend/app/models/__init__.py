"""Import the complete schema for Alembic and the backend."""

from .base import Base
from .exams import ExamInfo, GradSchoolInfo
from .grading import HomeworkGradingItem, HomeworkSubmission
from .knowledge import KnowledgePoint, UserKnowledgeState
from .library import Document, DocumentChunk, Folder, Note
from .planning import FocusSession, StudyPlan, StudyTask
from .practice import ExamPaper, Question, QuestionAttempt, WrongQuestion
from .reading import ChatMessage, ChatSession, PdfHighlight
from .users import User, UserProfile

__all__ = [
    "Base",
    "User",
    "UserProfile",
    "Folder",
    "Document",
    "Note",
    "DocumentChunk",
    "PdfHighlight",
    "ChatSession",
    "ChatMessage",
    "KnowledgePoint",
    "UserKnowledgeState",
    "Question",
    "ExamPaper",
    "QuestionAttempt",
    "WrongQuestion",
    "HomeworkSubmission",
    "HomeworkGradingItem",
    "StudyPlan",
    "StudyTask",
    "FocusSession",
    "ExamInfo",
    "GradSchoolInfo",
]
