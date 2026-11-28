"""
Що таке «задача на сьогодні» і перенесення невиконаних задач.
Одне правило для екрана Today (/api/today) і для чат-агента.
"""

from datetime import date, datetime

from sqlalchemy import and_, or_
from sqlalchemy.orm import Session

from models.database import Status, Task

MOVED_PREFIX = "Moved from"


def day_label(d: date) -> str:
    """28 Nov — коротка дата для причини переносу (UI англомовний)."""
    return f"{d.day} {d:%b}"


def today_filter(today: date):
    """Сьогоднішня задача: дата = сьогодні, або позначка «сьогодні» без дати."""
    return or_(Task.deadline == today, and_(Task.is_today.is_(True), Task.deadline.is_(None)))


def forward_overdue(db: Session) -> list[Task]:
    """Невиконані задачі з минулою датою переходять на сьогодні (з причиною), щоб не загубились."""
    today = date.today()
    overdue = db.query(Task).filter(
        Task.completed.is_(False),
        Task.deadline.isnot(None),
        Task.deadline < today,
    ).all()
    for t in overdue:
        t.reschedule_reason = f"{MOVED_PREFIX} {day_label(t.deadline)}: not done"
        t.deadline = today
        if t.scheduled_time:
            t.scheduled_time = datetime.combine(today, t.scheduled_time.time())
        t.is_today = True
        t.status = Status.today
    if overdue:
        db.commit()
    return overdue
