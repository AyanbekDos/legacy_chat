from __future__ import annotations

import json
import random
import re
import textwrap
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from typing import List
from zipfile import ZipFile, BadZipFile

from .config import PERSONA_DOCS_DIR, PROCESSING_STAGES, PROMPTS_DIR
from .models import Persona, Upload
from . import db

EXECUTOR = ThreadPoolExecutor(max_workers=2)


class PipelineError(Exception):
    pass


def enqueue_upload(upload_id: int):
    EXECUTOR.submit(_run_pipeline, upload_id)


def _run_pipeline(upload_id: int):
    upload = Upload.get(upload_id)
    if not upload:
        return

    persona = Persona.get(upload.persona_id)
    try:
        _update(upload, "parsing", 0.1)
        messages = _parse_zip(upload.file_path)

        _update(upload, "exemplar_selection", 0.3)
        exemplars = _select_exemplars(messages)

        _update(upload, "prompt_generation", 0.6)
        prompt = _build_prompt(persona, exemplars)
        _store_prompt(persona.id, prompt)

        _update(upload, "rag_indexing", 0.9)
        _index_mock(persona.id, messages)

        _update(upload, "ready", 1.0)
        persona.update_status("ready")
    except PipelineError as exc:
        upload.mark_error(str(exc))
        persona.update_status("error")


def _update(upload: Upload, stage: str, progress: float):
    if stage not in PROCESSING_STAGES:
        raise ValueError(f"Unknown stage {stage}")
    upload.update_status(stage, progress)


def _parse_zip(path: Path) -> List[dict]:
    if not path.exists():
        raise PipelineError("Uploaded file missing on disk")

    try:
        with ZipFile(path, "r") as zf:
            for name in zf.namelist():
                if name.endswith(".txt"):
                    data = zf.read(name).decode("utf-8", errors="ignore")
                    return _parse_whatsapp_text(data)
    except BadZipFile as exc:
        raise PipelineError(f"Invalid ZIP file: {exc}") from exc
    raise PipelineError("No chat text found in archive")


LINE_PATTERNS = [
    re.compile(r"^(\d{1,2}[./]\d{1,2}[./]\d{2,4}),?\s+(\d{1,2}:\d{2})\s+-\s+([^:]+):\s+(.*)$"),
    re.compile(r"^\[(\d{1,2}[./]\d{1,2}[./]\d{2,4}),\s+(\d{1,2}:\d{2}:\d{2})\]\s+([^:]+):\s+(.*)$"),
]


def _parse_whatsapp_text(raw: str) -> List[dict]:
    messages: List[dict] = []
    current = None

    for line in raw.splitlines():
        line = line.strip()
        if not line:
            continue

        parsed = _parse_line(line)
        if parsed:
            if current:
                messages.append(current)
            current = parsed
        elif current:
            current["text"] += " " + line

    if current:
        messages.append(current)

    if not messages:
        raise PipelineError("Не удалось распарсить сообщения. Проверьте формат экспорта WhatsApp.")
    return messages


def _parse_line(line: str):
    for pattern in LINE_PATTERNS:
        match = pattern.match(line)
        if match:
            date_str, time_str, sender, text = match.groups()
            timestamp = _parse_timestamp(date_str, time_str)
            return {"timestamp": timestamp, "sender": sender.strip(), "text": text.strip()}
    return None


def _parse_timestamp(date_str: str, time_str: str) -> str:
    date_formats = ["%d.%m.%Y", "%d/%m/%Y", "%m/%d/%Y", "%d.%m.%y", "%d/%m/%y"]
    time_formats = ["%H:%M", "%H:%M:%S"]
    for df in date_formats:
        for tf in time_formats:
            try:
                dt = datetime.strptime(f"{date_str} {time_str}", f"{df} {tf}")
                return dt.isoformat()
            except ValueError:
                continue
    return f"{date_str} {time_str}"


def _select_exemplars(messages: List[dict], limit: int = 30) -> List[dict]:
    if len(messages) <= limit:
        return messages
    # Pick a mix of earliest, latest, and random to cover breadth.
    sample = messages[:limit // 3] + messages[-limit // 3 :]
    remaining = [m for m in messages if m not in sample]
    random.shuffle(remaining)
    sample += remaining[: limit - len(sample)]
    return sample[:limit]


def _build_prompt(persona: Persona | None, exemplars: List[dict]) -> str:
    relation = persona.relation if persona and persona.relation else "близкий человек"
    story = persona.story if persona and persona.story else "Описание не предоставлено."
    template_path = PROMPTS_DIR / "persona-templates" / "master-prompt.md"
    template = template_path.read_text(encoding="utf-8")

    exemplar_lines = []
    for item in exemplars:
        timestamp = item.get("timestamp", "")
        sender = item.get("sender", "")
        text = item.get("text", "")
        exemplar_lines.append(f"- [{timestamp}] {sender}: {text}")
    exemplar_block = "\n".join(exemplar_lines)

    placeholders = {
        "name": relation,
        "relation": relation,
        "story": story,
        "tone": "тёплый, заботливый тон общения",
        "phrases": "использует разговорные выражения семьи",
        "format": "короткие сообщения, смайлы по необходимости",
        "topics": "повседневные темы, поддержка, воспоминания",
        "taboo": "не обсуждать болезненные темы без запроса",
        "support": "напоминай о хороших моментах, подбадривай мягко",
        "difficult_topics": "отвечай честно, но бережно, делай паузы",
        "exemplars": exemplar_block,
    }

    for key, value in placeholders.items():
        template = template.replace(f"{{{{{key}}}}}", value)

    return template


def _store_prompt(persona_id: int, prompt: str):
    db.execute(
        """
        INSERT INTO persona_prompts (persona_id, content)
        VALUES (?, ?)
        """,
        (persona_id, prompt),
    )

    persona_dir = PERSONA_DOCS_DIR / str(persona_id)
    persona_dir.mkdir(parents=True, exist_ok=True)
    prompt_path = persona_dir / "prompt.md"
    prompt_path.write_text(prompt, encoding="utf-8")


def _index_mock(persona_id: int, messages: List[dict]):
    # Placeholder for RAG indexing. We simulate work.
    time.sleep(0.5)
    log_path = Path("logs") / "rag_index.log"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with log_path.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"persona_id": persona_id, "messages_indexed": len(messages)}) + "\n")
