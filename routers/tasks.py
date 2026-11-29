"""
PATCH /api/tasks/{id}/done    — toggle the "completed" checkbox on Today panel
POST  /api/tasks/{id}/forward — push an overdue task to the next day
POST  /api/tasks/{id}/restore — Undo for forward (restore the previous date)
"""

from datetime import date, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from models.database import Priority, Status, Task, get_db
from models.schemas import QuickTaskCreate, TaskDoneUpdate, TaskRestore, TaskTimeLog
from routers.views import _serialize_task
from services.today import day_label

router = APIRouter(prefix="/api/tasks", tags=["tasks"])


@router.get("/all")
def all_tasks(db: Session = Depends(get_db)):
    """Усі завдання з дедлайном: для екранів Week / Month / Year нового інтерфейсу."""
    tasks = db.query(Task).filter(Task.deadline.isnot(None)).all()
    return {"tasks": [_serialize_task(t) for t in tasks]}


@router.post("/quick-add")
def quick_add_task(payload: QuickTaskCreate, db: Session = Depends(get_db)):
    """Bypasses chat for fast, no-friction task entry (Today panel "+ Add Task")."""
    title = payload.title.strip()
    if not title:
        raise HTTPException(status_code=400, detail="Title is required")

    today = date.today()
    scheduled_dt = None
    if payload.scheduled_time:
        try:
            hh, mm = (int(p) for p in payload.scheduled_time.split(":"))
            scheduled_dt = datetime.combine(today, datetime.min.time()).replace(hour=hh, minute=mm)
        except (ValueError, TypeError):
            scheduled_dt = None

    priority = payload.priority if payload.priority in Priority._value2member_map_ else "medium"

    task = Task(
        raw_input=title,
        title=title,
        priority=Priority(priority),
        estimated_time=30,
        deadline=today,
        scheduled_time=scheduled_dt,
        is_today=True,
        is_top_task=payload.is_top_task,
        status=Status.today,
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    return {"ok": True, "id": task.id, "title": task.title}


@router.patch("/{task_id}/done")
def set_task_done(task_id: int, payload: TaskDoneUpdate, db: Session = Depends(get_db)):
    task = db.get(Task, task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    task.completed = payload.done
    task.status = Status.done if payload.done else Status.today
    db.commit()
    return {"ok": True, "id": task.id, "completed": task.completed}


@router.post("/{task_id}/forward")
def forward_task(task_id: int, db: Session = Depends(get_db)):
    task = db.get(Task, task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    # стан до перенесення: інтерфейс поверне його в /restore, якщо натиснуть Undo
    previous = {
        "deadline": task.deadline.isoformat() if task.deadline else None,
        "scheduled_time": task.scheduled_time.isoformat() if task.scheduled_time else None,
        "is_today": task.is_today,
        "reschedule_reason": task.reschedule_reason,
    }

    today = date.today()
    base_date = task.deadline if task.deadline and task.deadline >= today else today
    new_deadline = base_date + timedelta(days=1)

    if task.scheduled_time:
        task.scheduled_time = datetime.combine(new_deadline, task.scheduled_time.time())
    task.deadline = new_deadline
    task.is_today = False
    task.reschedule_reason = f"Pushed from {day_label(base_date)}"
    db.commit()
    return {"ok": True, "id": task.id, "new_deadline": task.deadline.isoformat(), "previous": previous}


@router.post("/{task_id}/restore")
def restore_task(task_id: int, payload: TaskRestore, db: Session = Depends(get_db)):
    """Undo після перенесення: повертає дату, час і причину, які були до /forward."""
    task = db.get(Task, task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    try:
        task.deadline = date.fromisoformat(payload.deadline) if payload.deadline else None
        task.scheduled_time = datetime.fromisoformat(payload.scheduled_time) if payload.scheduled_time else None
    except ValueError:
        raise HTTPException(status_code=422, detail="Bad date format")
    task.is_today = payload.is_today
    task.reschedule_reason = payload.reschedule_reason
    task.status = Status.done if task.completed else (Status.today if task.is_today else Status.inbox)
    db.commit()
    return {"ok": True, "id": task.id}


@router.patch("/{task_id}/log-time")
def log_task_time(task_id: int, payload: TaskTimeLog, db: Session = Depends(get_db)):
    task = db.get(Task, task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    task.actual_minutes = payload.actual_minutes
    if payload.task_type:
        task.task_type = payload.task_type
    db.commit()
    return {"ok": True, "id": task.id, "actual_minutes": task.actual_minutes, "task_type": task.task_type}


@router.get("/tracker-stats")
def tracker_stats(db: Session = Depends(get_db)):
    tasks = db.query(Task).filter(Task.actual_minutes.isnot(None)).all()
    items = [
        {
            "id": t.id,
            "title": t.title,
            "task_type": t.task_type,
            "estimated_minutes": t.estimated_time,
            "actual_minutes": t.actual_minutes,
            "efficiency_pct": round(t.estimated_time / t.actual_minutes * 100)
            if t.actual_minutes else None,
        }
        for t in tasks
    ]
    return {"tasks": items}
