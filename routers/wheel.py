"""
GET  /wheel           — Колесо Балансу: оцінки користувача + "план" (як розподілено час задач).
POST /wheel/insights  — короткі поради ШІ на основі колеса і плану.

Оцінки (score) змінюються ВИКЛЮЧНО через чат-агента (tool update_wheel_score
у services/gemini_agent.py) — прямого PATCH/POST тут навмисне немає,
щоб дотриматись принципу "редагувати тільки через чат" з макета.
"""

from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from core.config import settings
from models.database import Task, WheelScore, get_db
from services import gemini_agent

router = APIRouter()


def plan_minutes_by_category(db: Session) -> dict[str, int]:
    """Скільки хвилин задач припадає на кожну сферу у вікні ±6 днів від сьогодні."""
    today = date.today()
    tasks = (
        db.query(Task)
        .filter(
            Task.wheel_category.isnot(None),
            Task.deadline >= today - timedelta(days=6),
            Task.deadline <= today + timedelta(days=6),
        )
        .all()
    )
    minutes = {cat: 0 for cat in settings.wheel_categories}
    for t in tasks:
        if t.wheel_category in minutes:
            minutes[t.wheel_category] += t.estimated_time or 0
    return minutes


@router.get("/wheel")
def get_wheel(db: Session = Depends(get_db)):
    scores = {s.category: s.score for s in db.query(WheelScore).all()}
    minutes = plan_minutes_by_category(db)
    has_plan = any(minutes.values())
    # гарантуємо, що у відповіді завжди всі 8 категорій, навіть якщо
    # користувач ще не заповнив частину з них через чат.
    # plan: 1 година задач у плані = 1 поділка, максимум 9 (None, якщо в плані немає сфер).
    # Абсолютна шкала: нова задача в одній сфері не "стискає" інші.
    return {
        "categories": [
            {
                "category": cat,
                "score": scores.get(cat, 5),
                "plan": min(9, round(minutes[cat] / 60, 1)) if has_plan else None,
                "plan_minutes": minutes[cat],
            }
            for cat in settings.wheel_categories
        ]
    }


@router.post("/wheel/insights")
def wheel_insights(db: Session = Depends(get_db)):
    try:
        text = gemini_agent.insights(db, plan_minutes_by_category(db))
    except Exception as exc:  # ШІ недоступний (ключ, ліміт, мережа)
        raise HTTPException(status_code=503, detail="AI is not available") from exc
    return {"text": text}
