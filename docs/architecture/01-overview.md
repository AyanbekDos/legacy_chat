# Architecture Overview

- Три контура: SPA загрузки, Flask backend с воркером, мессенджер-боты (Telegram dev, WhatsApp prod).
- Общая БД метаданных (SQLite для MVP, перспективное обновление до Postgres) отслеживает personas, загрузки и статусы.
- Qdrant служит векторным хранилищем для сообщений и эталонов; Gemini генерирует ответы.
- Fallback storyteller отвечает, если persona не готова.
