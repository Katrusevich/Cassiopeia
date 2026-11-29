"""Pydantic request/response bodies (separate from the SQLAlchemy models in database.py)."""

from pydantic import BaseModel


class TaskDoneUpdate(BaseModel):
    done: bool


class TaskTimeLog(BaseModel):
    actual_minutes: int
    task_type: str | None = None


class TaskRestore(BaseModel):
    """Стан задачі до перенесення (його повертає /forward) — для Undo."""
    deadline: str | None = None  # "YYYY-MM-DD"
    scheduled_time: str | None = None  # ISO datetime
    is_today: bool = False
    reschedule_reason: str | None = None


class VisionUpdate(BaseModel):
    content: str


class QuickTaskCreate(BaseModel):
    title: str
    is_top_task: bool = False
    scheduled_time: str | None = None  # "HH:MM"
    priority: str = "medium"
