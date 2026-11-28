"""Довідка для агента з бази: задачі на сьогодні й тиждень, календар, нагадування на початку дня, колесо, vision."""

from datetime import date, datetime, timedelta

from sqlalchemy.orm import Session

from models.database import ChatMessage, Task, VisionMission, WheelScore
from services.today import MOVED_PREFIX, today_filter


def build_today_context(db: Session) -> str:
    tasks = (
        db.query(Task)
        .filter(today_filter(date.today()), Task.completed.is_(False))
        .all()
    )
    if not tasks:
        return "На сьогодні задач не заплановано."
    lines = [
        f"- id={t.id} | {'[TOP]' if t.is_top_task else '[MINOR]'} {t.title} | priority={t.priority.value} | "
        f"{t.estimated_time}хв | deadline={t.deadline or '-'} | "
        f"time={t.scheduled_time.strftime('%H:%M') if t.scheduled_time else '-'}"
        f"{' | reason=' + t.reschedule_reason if t.reschedule_reason else ''}"
        for t in tasks
    ]
    return "\n".join(lines)


WEEKDAYS_UK = ["понеділок", "вівторок", "середа", "четвер", "п'ятниця", "субота", "неділя"]


def build_calendar(today: date) -> str:
    """Готова таблиця 'дата — день тижня' на 8 днів: моделі не треба рахувати дати самій."""
    lines = []
    for i in range(8):
        d = today + timedelta(days=i)
        label = "сьогодні" if i == 0 else "завтра" if i == 1 else ""
        lines.append(f"- {d.isoformat()} — {WEEKDAYS_UK[d.weekday()]}{' (' + label + ')' if label else ''}")
    return "\n".join(lines)


def build_upcoming_context(db: Session) -> str:
    today = date.today()
    tasks = (
        db.query(Task)
        .filter(
            Task.completed.is_(False),
            Task.deadline > today,
            Task.deadline <= today + timedelta(days=7),
        )
        .order_by(Task.deadline)
        .all()
    )
    if not tasks:
        return "На найближчий тиждень задач немає."
    return "\n".join(
        f"- id={t.id} | {t.title} | {t.deadline}"
        f"{' ' + t.scheduled_time.strftime('%H:%M') if t.scheduled_time else ''} | priority={t.priority.value}"
        for t in tasks
    )


def build_day_start_note(db: Session, now: datetime) -> str:
    """На перше повідомлення дня агент нагадує про задачі, перенесені з минулих днів."""
    midnight = datetime.combine(now.date(), datetime.min.time())
    if db.query(ChatMessage).filter(ChatMessage.role == "user", ChatMessage.created_at >= midnight).count() > 1:
        return ""
    moved = (
        db.query(Task)
        .filter(today_filter(now.date()), Task.completed.is_(False), Task.reschedule_reason.like(f"{MOVED_PREFIX}%"))
        .all()
    )
    if not moved:
        return ""
    items = "; ".join(f"{t.title} ({t.reschedule_reason})" for t in moved)
    return (
        "ПОЧАТОК ДНЯ: це перше повідомлення користувача сьогодні. Спершу коротко "
        f"нагадай, що ці невиконані задачі перенесено на сьогодні: {items}. "
        "Запропонуй кнопками: лишити на сьогодні, перенести чи видалити. Потім відповідай на повідомлення."
    )


def build_wheel_context(db: Session) -> str:
    scores = db.query(WheelScore).all()
    if not scores:
        return "Колесо Балансу ще не заповнене."
    return ", ".join(f"{s.category}: {s.score}/9" for s in scores)


def build_vision_context(db: Session) -> str:
    row = db.query(VisionMission).first()
    if not row or not row.content.strip():
        return "Ще не заповнено (сторінка /vision)."
    return row.content.strip()
