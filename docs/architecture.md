# Legacy Chat — Архитектура

## 1. Обзор
Система состоит из трёх основных контуров:
1. **Веб-интерфейс загрузки**: SPA для инструкции, формы и прогресса.
2. **Сервис обработки переписок**: API для приёма ZIP, парсинг, генерация стиля, индексация в Qdrant.
3. **Контур мессенджеров**: Telegram-бот (локально) и WhatsApp Business API бот (прод) для диалогов.

Все контуры объединены общей БД/хранилищем метаданных, где хранится статус агентов, ссылка на промпт и коллекция в Qdrant.

## 2. Компоненты

### 2.1 Frontend (SPA)
- Встроенный в Flask (Jinja + статические файлы) или отдельный React/Vite.
- Функционал:
  - Отображение инструкции по экспорту.
  - Форма (file upload + поля): отправляет multipart на `/api/uploads`.
  - Поллинг `/api/uploads/{id}/status` для прогресса.
  - Privacy-блок + CTA на Telegram/WhatsApp.

### 2.2 Backend (Flask)
- **API `/api/uploads` (POST)**: принимает ZIP + метаданные, создаёт запись в БД и ставит задачу в очередь.
- **API `/api/uploads/{id}/status` (GET)**: возвращает стадии обработки.
- **Background worker (Celery/RQ/простой thread)**:
  1. Распаковывает ZIP, парсит текст (WhatsApp формат).
  2. Очищает сообщения, строит структуру (участник, timestamp, text).
  3. Определяет 20–30 эталонов (кластеризация/эвристика).
  4. Формирует мастер-промпт (Markdown/JSON) и сохраняет в хранилище.
  5. Генерирует эмбеддинги (Gemini или другой encoder), записывает в Qdrant.
  6. Обновляет статус агента (готов).
- **Metadata Store**:
  - Таблица `personas`: id, phone, relation, bio, status, qdrant_collection, prompt_path.
  - Таблица `uploads`: id, persona_id, file_path, status, error.

### 2.3 Qdrant
- Отдельная коллекция или фильтры на общую коллекцию.
- Векторы: эмбеддинги сообщений и эталонов.
- Payload: ссылки на сырой текст, speaker, timestamp.

### 2.4 Storage
- **Raw files**: локальный диск (`/data/uploads/{uuid}.zip`) или облачный бакет.
- **Processed prompts**: `docs/personas/{persona-id}/prompt.md`.
- **Logs**: `/logs/uploads.log`.

### 2.5 Мессенджер-боты
- **Telegram Bot**:
  - Webhook (Flask endpoint) или polling worker.
  - Отправитель определяется по `chat_id`; используется тестовая persona mapping.
  - Для неизвестных пользователей включается «агент-рассказчик».
- **WhatsApp Business API Bot**:
  - Endpoint `/webhook/whatsapp`: проверка подписи, парсинг входящего сообщения.
  - Sender phone → lookup persona → загрузка промпта и RAG контекста.
  - Ответ генерируется через Gemini (см. 2.6) и отправляется через WhatsApp Cloud API.
  - Если persona не готова, отправляется message от агента-рассказчика.

### 2.6 LLM Service (Gemini)
- **Prompt builder**:
  - System prompt: безопасность + дисклеймер.
  - Persona prompt: мастер-промпт из `docs/personas/...`.
  - Context: последние сообщения + retrieved snippets (Qdrant).
- **LLM client**:
  - Вызывает Gemini 1.5/1.1 (text generation).
  - Добавляет «Я ии-копия» в конце.
  - Логирует запрос/ответ (для отладки).

### 2.7 Agent Storyteller (Fallback)
- Простой шаблон ответа с ссылкой на сайт и инструкциями.
- Вызывается, если:
  - persona отсутствует;
  - статус `processing`;
  - RAG retrieval вернул пусто.

## 3. Потоки данных

### 3.1 Загрузка и обучение
1. Пользователь загружает ZIP через SPA.
2. Backend сохраняет файл, создаёт `upload` и `persona` (если новой).
3. Worker обрабатывает стадии:
   - `parsing` → `exemplar_selection` → `prompt_generation` → `rag_indexing`.
4. После завершения статус `ready`, persona доступна ботам.

### 3.2 Диалог (Telegram/WhatsApp)
1. Входящее сообщение → webhook → определяем persona.
2. Если status != ready → agent storyteller.
3. Иначе выполняем Retrieval (Qdrant) + Prompt build.
4. LLM генерирует ответ, добавляем дисклеймер.
5. Отправляем через соответствующий API; обновляем историю в БД.

## 4. Интеграции и конфигурация
- `.env` содержит:
  - `GEMINI_API_KEY`
  - `QDRANT_URL`, `QDRANT_API_KEY`
  - `WHATSAPP_TOKEN`, `WHATSAPP_PHONE_ID`, `WHATSAPP_VERIFY_TOKEN`
  - `TELEGRAM_BOT_TOKEN`
  - `UPLOAD_STORAGE_PATH`
- `core-config.yaml` указывает на `docs/prd.md`, `docs/architecture.md`, шардированные пути.

## 5. Безопасность и приватность
- Загруженные ZIP хранятся шифрованно (опционально LUKS/disk encryption).
- Доступ к `uploads` API можно ограничить basic auth/token даже для демо.
- Логи должны маскировать номера телефонов.
- На сайте видимый Privacy Policy + объяснение хранения.

## 6. Масштабирование и развёртывание
- **Dev**: Docker Compose (Flask + worker + Qdrant local + ngrok для Telegram/WhatsApp).
- **Prod**:  
  - Flask + gunicorn на VM/Render/Heroku.  
  - Qdrant Managed (спонсор).  
  - WhatsApp Cloud API (Meta).  
  - Telegram webhook (через HTTPS endpoint).
- Очередь: Redis/RabbitMQ; при отсутствии можно стартовать простой thread, но на проде лучше Celery+Redis.

## 7. Открытые вопросы
1. Нужен ли отдельный сервис для генерации эталонов (вынести в Lambda)?
2. Хранить ли историю диалогов (для дообучения/отладки) и в каком объёме?
3. Поддерживать ли несколько языков в промптах и UI?
4. Нужен ли авто-архив персон после окончания хакатона?
