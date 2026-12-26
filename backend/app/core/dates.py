"""Use one calendar for wrong-book filters, study tasks and reports."""

from datetime import date, datetime, time
from zoneinfo import ZoneInfo

from app.core.settings import settings


def today() -> date:
    return datetime.now(ZoneInfo(settings().study_timezone)).date()


def midnight(day: date) -> datetime:
    return datetime.combine(day, time.min, tzinfo=ZoneInfo(settings().study_timezone))
