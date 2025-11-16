# Components

## Frontend SPA
- Инструкция экспорта, форма загрузки ZIP, прогресс-бар, privacy-блок, CTA к ботам.
- Поллинг статуса `/api/uploads/{id}/status`.

## Backend (Flask)
- REST API (`/api/uploads`, `/status`), хранение файлов, логика прогресса.
- Метаданные: для MVP используется SQLite-файл (`/data/app.db`) с таблицами `personas`, `uploads`, `messages`. Когда понадобится масштабирование, можно мигрировать на Postgres без изменения схем.
- Background worker (Celery/RQ/thread) выполняет pipeline:
  1. Распаковка ZIP, очистка сообщений.
  2. Выбор эталонов.
  3. Формирование промпта.
  4. Создание эмбеддингов и индексирование в Qdrant.
- История диалогов при необходимости сохраняется в SQLite (или позже в Postgres).

## Qdrant
- Коллекции/фильтры на persona ID.
- Payload: speaker, timestamp, text.

## Storage
- Raw ZIP (локальный диск/облако) → `/data/uploads/{persona-id}/{timestamp}.zip`.
- **Prompt library** (`prompts/`):
  - `prompts/system/` — системные инструкции (safety, diskleimer, storyteller).
  - `prompts/persona-templates/` — шаблоны для генерации мастер-промпта (структура Markdown/JSON).
- **Мастер-промпты** сохраняются в SQLite (таблица `persona_prompts` с полями `persona_id`, `version`, `content`, `metadata`). Для отладки можно дополнительно писать копию в `docs/personas/{id}/prompt.md`.
- Логи: `/logs/uploads.log`.

## Messenger Bots
- Telegram webhook/polling для тестов.
- WhatsApp Cloud API webhook для продакшена (подпись, нормализация).
- Общая логика: определить persona → собрать контекст → вызвать LLM → добавить дисклеймер.

- System prompt комбинирует `prompts/system/safety.txt`, `prompts/system/retrieval.txt` и базовый LLM prompt.
- Persona prompt берётся из SQLite (последняя версия), при необходимости экспортируется в `docs/personas/{id}/prompt.md`.
- Context (диалог + RAG snippets) передаётся в Gemini 2.5 Flash.
- Ответ логируется, добавляется «Я ии-копия».

## Storyteller
- Шаблон ответа со ссылкой на сайт.
- Используется при статусах `new`, `processing`, `missing`.
