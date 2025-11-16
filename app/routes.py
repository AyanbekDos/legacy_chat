from __future__ import annotations

import uuid
from flask import Blueprint, jsonify, request

from .config import UPLOADS_DIR, allowed_file, max_upload_bytes
from .models import Persona, Upload
from .pipeline import enqueue_upload

api = Blueprint("api", __name__, url_prefix="/api")


def _normalize_phone(phone: str) -> str:
    return "".join(filter(str.isdigit, phone or ""))


@api.route("/uploads", methods=["POST"])
def create_upload():
    if "file" not in request.files:
        return jsonify({"error": "Файл не найден"}), 400

    file = request.files["file"]
    phone = _normalize_phone(request.form.get("phone", ""))
    relation = request.form.get("relation", "")
    story = request.form.get("story", "")
    consent = request.form.get("consent")

    if not phone:
        return jsonify({"error": "Укажите номер телефона"}), 400
    if not consent:
        return jsonify({"error": "Подтвердите согласие"}), 400
    if file.filename == "" or not allowed_file(file.filename):
        return jsonify({"error": "Нужен ZIP-файл экспорта WhatsApp"}), 400

    file.seek(0, 2)
    size = file.tell()
    file.seek(0)
    if size > max_upload_bytes():
        return jsonify({"error": "Файл слишком большой"}), 400

    persona = Persona.get_by_phone(phone)
    if not persona:
        persona = Persona.create(phone=phone, relation=relation, story=story)
    else:
        persona.update_status("processing")

    filename = f"{persona.id}-{uuid.uuid4().hex}.zip"
    save_path = UPLOADS_DIR / filename
    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    file.save(save_path)

    upload = Upload.create(persona_id=persona.id, filename=filename)
    enqueue_upload(upload.id)

    return jsonify({"upload_id": upload.id, "persona_id": persona.id}), 201


@api.route("/uploads/<int:upload_id>/status", methods=["GET"])
def upload_status(upload_id: int):
    upload = Upload.get(upload_id)
    if not upload:
        return jsonify({"error": "Загрузка не найдена"}), 404

    persona = Persona.get(upload.persona_id)
    return jsonify(
        {
            "upload_id": upload.id,
            "status": upload.status,
            "progress": upload.progress,
            "error": upload.error,
            "persona_status": persona.status if persona else None,
        }
    )
