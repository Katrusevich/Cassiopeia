"""Інструменти агента (function calling): кожна функція одразу змінює базу."""

from datetime import date, datetime, timedelta

from sqlalchemy.orm import Session

from models.database import Priority, Status, Task, WheelScore


def make_tools(db: Session, quick_replies_box: dict) -> list:
    """
    Повертає список Python-функцій, які Gemini SDK автоматично
    перетворить на function-declarations (automatic function calling).
    Кожна функція — це фактична мутація в БД, тобто виклик tool'а
    моделлю одразу застосовується, без проміжного підтвердження.

    quick_replies_box — мутабельний "контейнер" (closure), куди
    offer_quick_replies складає варіанти відповіді, щоб chat() потім міг
    віддати їх окремо від тексту в JSON-відповіді /chat.
    """

    def offer_quick_replies(options: list[str]) -> dict:
        """Показує користувачу 2-4 кнопки швидкого вибору замість вільного тексту.

        Args:
            options: Короткі варіанти відповіді (напр. ["Career", "Health", "Personal Growth"]).
        """
        quick_replies_box["options"] = options[:4]
        return {"ok": True, "shown": True}

    def create_task(
        title: str,
        priority: str,
        estimated_time_minutes: int,
        # Усі параметри обов'язкові й без None: google-genai 0.3.0 не приймає
        # в інструментах ні nullable-типи, ні значення за замовчуванням.
        # "Немає значення" модель передає як "" (рядки) або False.
        deadline: str,
        scheduled_time: str,
        wheel_category: str,
        is_today: bool,
        is_top_task: bool,
    ) -> dict:
        """Створює нову задачу в Inbox (або одразу в Today, якщо is_today=True).

        Args:
            title: Коротка назва задачі, макс 8 слів.
            priority: Один з "high", "medium", "low".
            estimated_time_minutes: Орієнтовний час виконання у хвилинах.
            deadline: Дата дедлайну у форматі YYYY-MM-DD, або порожній рядок.
            scheduled_time: Точний час у форматі HH:MM (24-год), якщо
                користувач його назвав (напр. "байдарки о 14:00"), інакше порожній рядок.
                Потрібен для сповіщень "час завдання настав".
            wheel_category: Одна з 8 категорій Колеса Балансу (точна англійська назва),
                до якої задача найближча за змістом (напр. спортзал → Health,
                реферат → Personal Growth, робота → "Career & Purpose").
                Порожній рядок лише якщо жодна не підходить. Від цього залежить
                "план" на Колесі Балансу.
            is_today: True, якщо задачу треба одразу поставити на сьогодні.
            is_top_task: True, якщо це одна з 3 головних задач на день.
        """
        deadline_date = None
        if deadline:
            try:
                deadline_date = datetime.strptime(deadline, "%Y-%m-%d").date()
            except ValueError:
                deadline_date = None
        if is_today and not deadline_date:
            deadline_date = date.today()
        if deadline_date:
            is_today = deadline_date == date.today()

        scheduled_dt = None
        if scheduled_time and deadline_date:
            try:
                hh, mm = (int(p) for p in scheduled_time.split(":"))
                scheduled_dt = datetime.combine(deadline_date, datetime.min.time()).replace(hour=hh, minute=mm)
            except (ValueError, TypeError):
                scheduled_dt = None

        # страховка від дублів: та сама назва на той самий день, ще не виконана
        same = (
            db.query(Task)
            .filter(
                Task.completed.is_(False),
                Task.deadline == deadline_date,
            )
            .all()
        )
        for existing in same:
            if existing.title.strip().lower() == title.strip().lower():
                return {"ok": False, "duplicate": True, "existing_task_id": existing.id, "title": existing.title}

        task = Task(
            raw_input=title,
            title=title,
            priority=Priority(priority) if priority in Priority._value2member_map_ else Priority.medium,
            estimated_time=estimated_time_minutes,
            deadline=deadline_date,
            scheduled_time=scheduled_dt,
            is_today=is_today,
            is_top_task=is_top_task,  # <-- ДОДАЛИ
            status=Status.today if is_today else Status.inbox,
            wheel_category=wheel_category or None,
        )
        db.add(task)
        db.commit()
        db.refresh(task)
        return {"ok": True, "task_id": task.id, "title": task.title}

    def update_wheel_score(category: str, score: int) -> dict:
        """Оновлює оцінку однієї категорії Колеса Балансу.

        Args:
            category: Точна англійська назва категорії (напр. "Health",
                "Career & Purpose").
            score: Оцінка від 1 до 9.
        """
        score = max(1, min(9, score))
        row = db.query(WheelScore).filter(WheelScore.category == category).first()
        if row:
            row.score = score
        else:
            row = WheelScore(category=category, score=score)
            db.add(row)
        db.commit()
        return {"ok": True, "category": category, "score": score}

    def postpone_tasks(task_ids: list[int], reason: str) -> dict:
        """Переносить перелічені задачі з сьогодні на завтра через форс-мажор.

        Args:
            task_ids: ID задач, які знімаються з сьогоднішнього плану.
            reason: Коротке пояснення причини (буде показане користувачу).
        """
        tomorrow = date.today() + timedelta(days=1)
        moved = []
        for tid in task_ids:
            task = db.get(Task, tid)
            if not task:
                continue
            task.deadline = tomorrow
            if task.scheduled_time:
                task.scheduled_time = datetime.combine(tomorrow, task.scheduled_time.time())
            task.is_today = False
            task.status = Status.inbox
            task.reschedule_reason = reason
            moved.append(task.id)
        db.commit()
        return {"ok": True, "moved_task_ids": moved, "reason": reason}

    def update_task(task_id: int, new_title: str, new_date: str, new_time: str, reason: str) -> dict:
        """Змінює існуючу задачу: назву, день і/або час. Порожній рядок = залишити як є.

        Args:
            task_id: id задачі з контексту.
            new_title: Нова назва, або порожній рядок, щоб лишити поточну.
            new_date: Новий день у форматі YYYY-MM-DD (з КАЛЕНДАРЯ), або порожній рядок.
            new_time: Новий час HH:MM (24-год), або порожній рядок, щоб лишити поточний.
            reason: Коротке пояснення для користувача, чому перенесено (порожньо, якщо лише назва).
        """
        task = db.get(Task, task_id)
        if not task:
            return {"ok": False, "error": f"task {task_id} not found"}
        if new_title.strip():
            task.title = new_title.strip()
        try:
            day = datetime.strptime(new_date, "%Y-%m-%d").date() if new_date else (task.deadline or date.today())
        except ValueError:
            return {"ok": False, "error": "new_date must be YYYY-MM-DD"}
        old_time = task.scheduled_time.strftime("%H:%M") if task.scheduled_time else ""
        time_str = new_time or old_time
        task.deadline = day
        task.scheduled_time = None
        if time_str:
            try:
                hh, mm = (int(p) for p in time_str.split(":"))
                task.scheduled_time = datetime.combine(day, datetime.min.time()).replace(hour=hh, minute=mm)
            except (ValueError, TypeError):
                return {"ok": False, "error": "new_time must be HH:MM"}
        task.is_today = day == date.today()
        task.status = Status.today if task.is_today else Status.inbox
        if new_date or reason.strip():
            # новий день → стара причина переносу вже не актуальна
            task.reschedule_reason = reason.strip() or None
        db.commit()
        return {"ok": True, "task_id": task.id, "title": task.title, "date": day.isoformat(), "time": time_str or None}

    def delete_task(task_id: int) -> dict:
        """Видаляє ОДНУ задачу назавжди. Лише за прямою командою користувача і після його підтвердження.

        Args:
            task_id: id задачі з контексту.
        """
        task = db.get(Task, task_id)
        if not task:
            return {"ok": False, "error": f"task {task_id} not found"}
        title = task.title
        db.delete(task)
        db.commit()
        return {"ok": True, "deleted_task_id": task_id, "title": title}

    return [offer_quick_replies, create_task, update_wheel_score, postpone_tasks, update_task, delete_task]
