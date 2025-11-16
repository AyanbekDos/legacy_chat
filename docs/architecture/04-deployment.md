# Deployment & Ops

- CI/CD: GitHub Actions строит образы API и worker, пушит в DigitalOcean Container Registry, триггерит App Platform.
- App Platform: два сервиса (HTTP API, background worker) + Redis + persistent volume `/data/uploads`.
- Secrets: Gemini/Qdrant/WhatsApp/Telegram в DO App Variables, DOCR токены в GitHub Secrets.
- Обсервабилити: App Platform логи + алерты; опция подключить внешние логи (Grafana/Loki).
- Dev окружение: Docker Compose (Flask API, worker, Redis, локальный Qdrant) + ngrok для webhook тестов.
