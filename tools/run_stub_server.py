"""Тестовий запуск бекенду: справжній FastAPI-застосунок, але агент Gemini замінено заглушкою (без ключа й мережі).
Перевіряє зв'язку інтерфейс ↔ бекенд: /chat, /api/today, /api/tasks/all, done, forward, quick-add."""
import os
import sys
import tempfile
from datetime import date, datetime, timedelta
from pathlib import Path

# Запуск з кореня проєкту:  .venv\Scripts\python tools\run_stub_server.py  → http://127.0.0.1:8010/app/
REPO = str(Path(__file__).resolve().parents[1])
DB = str(Path(tempfile.gettempdir()) / "cassiopeia_stub.db").replace("\\", "/")
os.environ["DATABASE_URL"] = f"sqlite:///{DB}"
os.environ["GEMINI_API_KEY"] = ""
os.chdir(REPO)
sys.path.insert(0, REPO)

if os.path.exists(DB):
    os.remove(DB)

from models.database import ChatMessage, Priority, SessionLocal, Status, Task, init_db  # noqa: E402
from services import gemini_agent  # noqa: E402

init_db()
with SessionLocal() as db:
    today = date.today()
    db.add_all([
        Task(raw_input="a", title="Prepare the product demo", priority=Priority.high, estimated_time=60, deadline=today,
             is_today=True, is_top_task=True, status=Status.today,
             scheduled_time=datetime.combine(today, datetime.min.time()).replace(hour=10)),
        Task(raw_input="b", title="Reply to investor emails", priority=Priority.medium, estimated_time=30, deadline=today,
             is_today=True, status=Status.today),
        Task(raw_input="c", title="Dentist appointment", priority=Priority.medium, estimated_time=60,
             deadline=today + timedelta(days=2), is_today=False, status=Status.inbox),
        # невиконана вчорашня: при відкритті Today має перейти на сьогодні з причиною
        Task(raw_input="d", title="Call the bank", priority=Priority.low, estimated_time=15,
             deadline=today - timedelta(days=1), is_today=False, status=Status.inbox),
    ])
    db.commit()


def fake_chat(db, user_message):
    """Заглушка агента: створює задачу з тексту повідомлення, як це робить tool create_task."""
    if "fail" in user_message.lower():
        raise RuntimeError("simulated Gemini failure")
    db.add(ChatMessage(role="user", content=user_message))
    db.add(Task(raw_input=user_message, title=user_message[:40], priority=Priority.high, estimated_time=30,
                deadline=date.today(), is_today=True, status=Status.today))
    reply = "Додала задачу на сьогодні. Що ще плануємо?"
    db.add(ChatMessage(role="model", content=reply))
    db.commit()
    return {"reply": reply, "quick_replies": ["Health", "Career"]}


gemini_agent.chat = fake_chat

import uvicorn  # noqa: E402
from main import app  # noqa: E402

uvicorn.run(app, host="127.0.0.1", port=8010, log_level="warning")
