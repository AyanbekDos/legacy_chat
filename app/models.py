from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from . import db
from .config import PROCESSING_STAGES, UPLOADS_DIR


@dataclass
class Persona:
    id: int
    phone: str
    relation: Optional[str]
    story: Optional[str]
    status: str

    @classmethod
    def get_by_phone(cls, phone: str) -> Optional["Persona"]:
        row = db.fetchone(
            "SELECT id, phone, relation, story, status FROM personas WHERE phone = ?",
            (phone,),
        )
        if row:
            return cls(**dict(row))
        return None

    @classmethod
    def create(cls, phone: str, relation: str, story: str) -> "Persona":
        persona_id = db.execute(
            """
            INSERT INTO personas (phone, relation, story, status)
            VALUES (?, ?, ?, 'processing')
            """,
            (phone, relation, story),
        )
        row = db.fetchone(
            "SELECT id, phone, relation, story, status FROM personas WHERE id = ?",
            (persona_id,),
        )
        return cls(**dict(row))

    @classmethod
    def get(cls, persona_id: int) -> Optional["Persona"]:
        row = db.fetchone(
            "SELECT id, phone, relation, story, status FROM personas WHERE id = ?",
            (persona_id,),
        )
        if row:
            return cls(**dict(row))
        return None

    def update_status(self, status: str):
        if status not in PROCESSING_STAGES and status not in {"processing", "new"}:
            raise ValueError(f"Unknown status: {status}")
        db.update(
            "UPDATE personas SET status = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
            (status, self.id),
        )
        self.status = status


@dataclass
class Upload:
    id: int
    persona_id: int
    filename: str
    status: str
    progress: float
    error: Optional[str]

    @classmethod
    def create(cls, persona_id: int, filename: str) -> "Upload":
        upload_id = db.execute(
            """
            INSERT INTO uploads (persona_id, filename, status, progress)
            VALUES (?, ?, 'queued', 0)
            """,
            (persona_id, filename),
        )
        return cls.get(upload_id)

    @classmethod
    def get(cls, upload_id: int) -> Optional["Upload"]:
        row = db.fetchone(
            """
            SELECT id, persona_id, filename, status, progress, IFNULL(error,'') as error
            FROM uploads WHERE id = ?
            """,
            (upload_id,),
        )
        if row:
            data = dict(row)
            data["error"] = data["error"] or None
            return cls(**data)
        return None

    def update_status(self, status: str, progress: float):
        db.update(
            """
            UPDATE uploads
            SET status = ?, progress = ?, updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (status, progress, self.id),
        )
        self.status = status
        self.progress = progress

    def mark_error(self, message: str):
        db.update(
            """
            UPDATE uploads
            SET status = 'error', error = ?, updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (message, self.id),
        )
        self.status = "error"
        self.error = message

    @property
    def file_path(self) -> Path:
        return UPLOADS_DIR / self.filename
