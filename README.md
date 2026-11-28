# Cassiopeia

Персональний ШІ-планувальник дня, де головна взаємодія — розмова.
Пишеш у чат, що треба зробити, а агент сам розкладає задачі по днях, переносить невиконане й радить, як збалансувати тиждень за Колесом балансу.

**Cassiopeia Team**, група КС43, ХНУ імені В. Н. Каразіна. Курс «Основи дизайну UI/UX».

## Посилання

| | Що працює |
|---|---|
| **Живий застосунок:** `https://<назва-сервісу>.onrender.com/` | Чат із Gemini, задачі й колесо зберігаються на сервері |
| **Демо без сервера:** https://katrusevich.github.io/Cassiopeia/ | Той самий інтерфейс; ШІ імітується, дані в браузері |

Живий сервер на безкоштовному тарифі засинає без відвідувачів: перше відкриття може тривати близько хвилини.

## Стек

- **Інтерфейс:** React 19, Vite, чистий CSS з дизайн-токенами (`ui-kit/src/styles/tokens.css`), Storybook для UI-kit.
- **Бекенд:** FastAPI, SQLAlchemy + SQLite.
- **ШІ:** Google Gemini з function calling (`services/gemini_agent.py` та `services/agent_*.py`).
- **Деплой:** GitHub Pages (демо), Render через `Dockerfile` (живий ШІ).

## Структура

```
main.py, core/, models/, routers/, services/   ← бекенд і агент
ui-kit/                                        ← інтерфейс: компоненти, екрани, Storybook
Dockerfile, .github/workflows/pages.yml        ← деплой
```

## Запуск локально (Windows, PowerShell)

```powershell
python -m venv .venv ; .venv\Scripts\Activate.ps1 ; pip install -r requirements.txt
copy .env.example .env      # впиши GEMINI_API_KEY (Google AI Studio)
cd ui-kit ; npm install ; npm run build:server ; cd ..
python main.py              # http://127.0.0.1:8000/app/
```

UI-kit у Storybook: `cd ui-kit ; npm run storybook` → http://localhost:6006.
Як швидко змінити кольори, шрифти й радіуси: [`ui-kit/HOW-TO-CHANGE.md`](ui-kit/HOW-TO-CHANGE.md).
