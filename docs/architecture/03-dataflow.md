# Data Flows

## Upload → Training
1. Пользователь отправляет форму → создаётся `upload` + `persona`.
2. Worker переключает статусы: `parsing` → `exemplar_selection` → `prompt_generation` → `rag_indexing`.
3. По завершении persona получает статус `ready`, доступна ботам.

## Conversation Flow
1. Сообщение приходит в Telegram/WhatsApp webhook.
2. Lookup persona:
   - Если `ready` → запрос в Qdrant за контекстом, сбор prompt.
   - Иначе → storyteller.
3. Gemini генерирует ответ; backend добавляет «Я ии-копия» и отправляет через соответствующий API.
4. История диалога сохраняется (для отладки/аналитики).
