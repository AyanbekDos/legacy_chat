# Legacy Chat — CI/CD на DigitalOcean

## 1. Обзор
Цель: автоматизировать развёртывание Flask backend + воркера + SPA на инфраструктуру DigitalOcean после каждого пуша в `main`. Ключевые компоненты:
- GitHub Actions (CI) — сборка образов, тесты, push в DigitalOcean Container Registry (DOCR).
- DigitalOcean App Platform или Droplet (Docker) — автодеплой с DOCR.
- Managed services:
  - Qdrant Managed (спонсор) — отдельный эндпоинт.
  - Managed PostgreSQL (или SQLite → позже Postgres) для метаданных.

## 2. Dockerизация
Создаём два образа:
1. `legacy-chat-api` — Flask + gunicorn, включает API, webhook-и, SPA статику.
2. `legacy-chat-worker` — Celery/RQ worker для обработки загрузок.

Файлы:
- `Dockerfile` (API):  
  ```
  FROM python:3.11-slim
  WORKDIR /app
  COPY requirements.txt .
  RUN pip install -r requirements.txt
  COPY . .
  ENV FLASK_ENV=production
  CMD ["gunicorn", "-b", "0.0.0.0:8080", "app:app"]
  ```
- `Dockerfile.worker`:  
  ```
  FROM python:3.11-slim
  WORKDIR /app
  COPY requirements.txt .
  RUN pip install -r requirements.txt
  COPY . .
  CMD ["celery", "-A", "tasks", "worker", "--loglevel=info"]
  ```
- `docker-compose.yml` (локально): запускает API, worker, Redis, Qdrant (dev).

## 3. DigitalOcean Container Registry (DOCR)
1. Создать реестр `legacy-chat`.
2. Сгенерировать токен доступа (Scopes: read/write).
3. В GitHub репо добавить Secrets:
   - `DOCR_HOST` (например, `registry.digitalocean.com`)
   - `DOCR_REPO` (например, `legacy-chat`)
   - `DOCR_USERNAME`, `DOCR_PASSWORD`
   - `DO_API_TOKEN` (для App Platform обновлений)
   - LLM/DB секреты (`GEMINI_API_KEY`, т.д.)

## 4. GitHub Actions Workflow (ci-deploy.yml)
```yaml
name: CI Deploy
on:
  push:
    branches: [main]
jobs:
  build-and-deploy:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: docker/setup-buildx-action@v3
      - uses: docker/login-action@v3
        with:
          registry: ${{ secrets.DOCR_HOST }}
          username: ${{ secrets.DOCR_USERNAME }}
          password: ${{ secrets.DOCR_PASSWORD }}
      - name: Build & push API image
        uses: docker/build-push-action@v5
        with:
          context: .
          file: Dockerfile
          push: true
          tags: ${{ secrets.DOCR_HOST }}/${{ secrets.DOCR_REPO }}/api:latest
      - name: Build & push worker image
        uses: docker/build-push-action@v5
        with:
          context: .
          file: Dockerfile.worker
          push: true
          tags: ${{ secrets.DOCR_HOST }}/${{ secrets.DOCR_REPO }}/worker:latest
      - name: Trigger App Platform deploy
        run: |
          curl -X POST \
            -H "Content-Type: application/json" \
            -H "Authorization: Bearer $DO_API_TOKEN" \
            https://api.digitalocean.com/v2/apps/${{ secrets.DO_APP_ID }}/deployments
        env:
          DO_API_TOKEN: ${{ secrets.DO_API_TOKEN }}
```

## 5. DigitalOcean App Platform конфигурация
1. Создать App → источник = контейнеры из DOCR.
2. Добавить два сервисных компонента:
   - `api-service`:
     - Образ: `registry.digitalocean.com/legacy-chat/api:latest`
     - План: Basic (512–1GB RAM).
     - Port 8080. HTTPS через встроенный HTTPS.
   - `worker-service`:
     - Образ: `.../worker:latest`
     - Тип компонента: Worker (без публичного порта).
3. Добавить Managed Redis (опционально) или внешнее соединение.
4. Environment variables (App-level):
   - `FLASK_ENV=production`
   - `DATABASE_URL`
   - `REDIS_URL`
   - `GEMINI_API_KEY`, `QDRANT_URL`, `QDRANT_API_KEY`
   - `WHATSAPP_*`, `TELEGRAM_BOT_TOKEN`
   - `UPLOAD_STORAGE_PATH=/var/data/uploads` (attach volume).
5. Storage: подключить Persistent Storage Volume к API и worker (общая директория `/data/uploads`). В этой же директории лежит SQLite-база `/data/app.db`, поэтому volume обязателен для сохранения метаданных между деплоями. При переходе на Postgres достаточно обновить переменную `DATABASE_URL`.

## 6. Secrets & конфиги
- Secrets храним в DigitalOcean App → раздел Variables → тип Secret.
- GitHub Actions хранят только токены для DOCR/DO API (не LLM ключи).
- Для локальной разработки `.env` (не коммитим).

## 7. Мониторинг и откат
- App Platform предоставляет логи и перезапуски контейнеров.
- Настроить alerting (Email/Slack) при падении деплоя.
- Для отката: в DO App → Deployments → выбрать предыдущий и Rollback.

## 8. To-do / открытые вопросы
1. Нужен ли CDN для статики SPA (например, Spaces + Cloudflare)?
2. Планируем ли горизонтально масштабировать worker (кол-во инстансов)?
3. Требуется ли отдельное окружение staging (вторая App Platform с другим DOCR тегом)?
