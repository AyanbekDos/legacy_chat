# Legacy Chat Prompt Library

```
prompts/
├── system/
│   ├── storyteller.txt       # fallback агент, который объясняет продукт
│   ├── safety.txt            # общие правила безопасности и дисклеймер
│   └── retrieval.txt         # инструкции по работе с памятью/RAG
├── persona-templates/
│   ├── master-prompt.md      # структура мастер-промпта (био, тон, табу, примеры)
│   └── exemplar-selection.md # подсказки для выбора 20–30 эталонов
└── llm/
    └── gemini-system.txt     # базовый системный prompt для вызовов Gemini
```

Использование:
- **System prompts** подключаются при инициализации LLM клиента.
- **Persona templates** используются worker'ом при генерации мастер-промпта (Gemini 2.5 Flash получает инструкцию + очищенные диалоги).
- **Master prompts** хранятся в SQLite (`persona_prompts`), но для удобства и отладки можно экспортировать их в `docs/personas/{id}/prompt.md`.
