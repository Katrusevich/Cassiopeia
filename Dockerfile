# Образ для Render (живий ШІ): збирає React-інтерфейс і запускає FastAPI.
# Ключ GEMINI_API_KEY задається в налаштуваннях Render (Environment), у образ він не потрапляє.

# 1) Збірка інтерфейсу ui-kit → dist (з base /app/, як віддає main.py)
FROM node:24-slim AS ui
WORKDIR /ui
COPY ui-kit/package.json ui-kit/package-lock.json ./
# npm install, а не npm ci: lock-файл з Windows неповний для Linux (див. .github/workflows/pages.yml)
RUN npm install --no-audit --no-fund
COPY ui-kit/ ./
RUN npm run build:server

# 2) Python-сервер
FROM python:3.12-slim
# київський час: «сьогодні» для задач і мітки чату рахуються за ним, а не за UTC
ENV TZ=Europe/Kyiv PYTHONUNBUFFERED=1
RUN apt-get update && apt-get install -y --no-install-recommends tzdata && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
COPY --from=ui /ui/dist ./ui-kit/dist
# Render передає порт у змінній PORT
CMD uvicorn main:app --host 0.0.0.0 --port ${PORT:-10000}
