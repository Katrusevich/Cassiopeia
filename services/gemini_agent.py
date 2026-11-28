"""
Чат-агент на Gemini з function calling: точка входу для /chat і AI insights.

Модель не просто парсить текст, а веде діалог і сама вирішує, який
"інструмент" викликати: створити задачу, оновити Колесо Балансу чи
перебудувати день при форс-мажорі.

Частини агента:
- agent_prompts.py — тексти інструкцій для моделі;
- agent_context.py — довідка з бази (задачі, календар, колесо, vision);
- agent_tools.py   — інструменти, які змінюють базу;
- цей файл         — підключення до Gemini, chat(), insights(), "done".
"""

from datetime import date, datetime, timedelta

from google import genai
from google.genai import types
from sqlalchemy.orm import Session

from core.config import settings
from models.database import ChatMessage, Task
from services.agent_context import (
    WEEKDAYS_UK,
    build_calendar,
    build_day_start_note,
    build_today_context,
    build_upcoming_context,
    build_vision_context,
    build_wheel_context,
)
from services.agent_prompts import INSIGHTS_INSTRUCTION, SYSTEM_INSTRUCTION
from services.agent_tools import make_tools
from services.today import MOVED_PREFIX, day_label, forward_overdue, today_filter


def forward_remaining_tasks(db: Session) -> str:
    """User typed "done" (finished for the day) — push unfinished today-tasks to tomorrow."""
    tomorrow = date.today() + timedelta(days=1)
    tasks = (
        db.query(Task)
        .filter(today_filter(date.today()), Task.completed.is_(False))
        .all()
    )
    for t in tasks:
        t.is_today = False
        t.reschedule_reason = f"{MOVED_PREFIX} {day_label(t.deadline or date.today())}: day marked done"
        t.deadline = tomorrow
        if t.scheduled_time:
            t.scheduled_time = datetime.combine(tomorrow, t.scheduled_time.time())
    db.commit()

    reply = (
        f"Noted — {len(tasks)} remaining task(s) moved to tomorrow."
        if tasks else "Noted — nothing left to forward, well done."
    )
    db.add(ChatMessage(role="user", content="done"))
    db.add(ChatMessage(role="model", content=reply))
    db.commit()
    return reply


_client: genai.Client | None = None


def _get_client() -> genai.Client:
    global _client
    if _client is None:
        # v1beta — та сама версія API, з якої check_models.py бере список моделей
        _client = genai.Client(
            api_key=settings.gemini_api_key,
            http_options=types.HttpOptions(api_version="v1beta"),
        )
    return _client


def chat(db: Session, user_message: str) -> dict:
    """
    Головна точка входу для POST /chat.
    1. Зберігає повідомлення користувача.
    2. Формує system-контекст з поточного стану дня та Колеса Балансу.
    3. Викликає Gemini з automatic function calling.
    4. Зберігає й повертає відповідь моделі (+ quick_replies, якщо агент
       викликав offer_quick_replies).
    """
    db.add(ChatMessage(role="user", content=user_message))
    db.commit()

    # пам'ять: переписка за останні chat_memory_days днів; старше — видаляємо з бази
    since = datetime.now() - timedelta(days=settings.chat_memory_days)
    db.query(ChatMessage).filter(ChatMessage.created_at < since).delete()
    db.commit()
    history = (
        db.query(ChatMessage)
        .order_by(ChatMessage.id.desc())
        .limit(settings.chat_history_limit)
        .all()
    )[::-1]
    # мітка [дата час] лише для моделі (у базі текст без неї), щоб агент розумів "що я питала 2 дні тому"
    contents = [
        types.Content(
            role="user" if m.role == "user" else "model",
            parts=[types.Part(
                text=f"[{m.created_at:%Y-%m-%d %H:%M}] {m.content}" if m.role == "user" else m.content
            )],
        )
        for m in history
    ]

    now = datetime.now()
    forward_overdue(db)
    system_instruction = SYSTEM_INSTRUCTION.format(
        day_start_note=build_day_start_note(db, now),
        today=now.date().isoformat(),
        now_time=now.strftime("%H:%M"),
        weekday=WEEKDAYS_UK[now.weekday()],
        calendar=build_calendar(now.date()),
        memory_days=settings.chat_memory_days,
        upcoming_context=build_upcoming_context(db),
        today_context=build_today_context(db),
        wheel_context=build_wheel_context(db),
        vision_context=build_vision_context(db),
    )

    quick_replies_box: dict = {}
    client = _get_client()
    response = client.models.generate_content(
        model=settings.gemini_model,
        contents=contents,
        config=types.GenerateContentConfig(
            system_instruction=system_instruction,
            tools=make_tools(db, quick_replies_box),  # automatic function calling
            temperature=0.4,
        ),
    )

    reply_text = response.text or "Готово."
    db.add(ChatMessage(role="model", content=reply_text))
    db.commit()
    return {"reply": reply_text, "quick_replies": quick_replies_box.get("options", [])}


def insights(db: Session, plan_minutes: dict[str, int]) -> str:
    """Короткі поради за колесом і планом (без інструментів і без запису в історію чату)."""
    prompt = INSIGHTS_INSTRUCTION.format(
        wheel=build_wheel_context(db),
        plan=", ".join(f"{cat}: {m}" for cat, m in plan_minutes.items()),
        today_tasks=build_today_context(db),
        upcoming=build_upcoming_context(db),
        vision=build_vision_context(db),
    )
    response = _get_client().models.generate_content(
        model=settings.gemini_model,
        contents=prompt,
        config=types.GenerateContentConfig(temperature=0.5),
    )
    return response.text or "Поки немає порад: додайте задачі зі сферами колеса."
