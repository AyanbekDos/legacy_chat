import os
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent.parent
PROMPTS_DIR = BASE_DIR / "prompts"
PERSONA_DOCS_DIR = BASE_DIR / "docs" / "personas"

# Storage paths
DATA_DIR = Path(os.environ.get("UPLOAD_STORAGE_PATH", BASE_DIR / "data"))
UPLOADS_DIR = DATA_DIR / "uploads"
LOGS_DIR = BASE_DIR / "logs"

# SQLite database file (for MVP)
DATABASE_PATH = Path(os.environ.get("DATABASE_URL", DATA_DIR / "app.db"))

# Ensure critical directories exist at import time
for path in (DATA_DIR, UPLOADS_DIR, LOGS_DIR, PERSONA_DOCS_DIR):
    path.mkdir(parents=True, exist_ok=True)

# Upload constraints
MAX_UPLOAD_SIZE_MB = int(os.environ.get("MAX_UPLOAD_SIZE_MB", 25))
ALLOWED_EXTENSIONS = {".zip"}

# Status constants
PROCESSING_STAGES = [
    "queued",
    "parsing",
    "exemplar_selection",
    "prompt_generation",
    "rag_indexing",
    "ready",
    "error",
]


def allowed_file(filename: str) -> bool:
    """Check if filename has an allowed extension."""
    suffix = Path(filename).suffix.lower()
    return suffix in ALLOWED_EXTENSIONS


def max_upload_bytes() -> int:
    return MAX_UPLOAD_SIZE_MB * 1024 * 1024
