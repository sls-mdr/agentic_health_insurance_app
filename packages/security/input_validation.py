"""ChatInput and upload validation (Spec 4.8)."""

import unicodedata
from typing import Literal

from pydantic import BaseModel

MAX_MESSAGE_CHARS = 2000
MAX_UPLOAD_BYTES = 5 * 1024 * 1024
ALLOWED_UPLOADS = {".pdf": "application/pdf", ".txt": "text/plain"}


class ChatInput(BaseModel):
    message: str
    insured_person_id: str


class ValidationProblem(BaseModel):
    code: Literal["empty", "too_long", "too_large", "wrong_type"]


def strip_control_chars(text: str) -> str:
    return "".join(ch for ch in text
                   if ch in "\n\t" or unicodedata.category(ch) != "Cc")


def validate_chat_input(message: str, insured_person_id: str) -> ChatInput | ValidationProblem:
    cleaned = strip_control_chars(message).strip()
    if not cleaned:
        return ValidationProblem(code="empty")
    if len(cleaned) > MAX_MESSAGE_CHARS:
        return ValidationProblem(code="too_long")
    return ChatInput(message=cleaned, insured_person_id=insured_person_id)


def validate_upload(filename: str, content_type: str, size: int) -> ValidationProblem | None:
    ext = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ALLOWED_UPLOADS.get(ext) != content_type.split(";")[0].strip().lower():
        return ValidationProblem(code="wrong_type")
    if size > MAX_UPLOAD_BYTES:
        return ValidationProblem(code="too_large")
    return None
