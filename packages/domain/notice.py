from datetime import date
from typing import Literal

from pydantic import BaseModel


class NoticeContent(BaseModel):
    is_notice: bool
    subject: str | None = None
    issuer: str | None = None
    decision: str | None = None
    reasoning: str | None = None
    notice_date: date | None = None
    dispatch_date: date | None = None
    received_date: date | None = None
    legal_remedy_text: str | None = None
    legal_remedy_status: Literal["present", "missing", "unclear"]


REVIEW_FIELDS = ("decision", "notice_date", "dispatch_date", "received_date",
                 "legal_remedy_status")
DATE_FIELDS = ("notice_date", "dispatch_date", "received_date")


def review_fields(content: NoticeContent) -> dict:
    """Fields the person confirms; dispatch date is prefilled with the notice date."""
    data = content.model_dump(mode="json")
    fields = {k: data[k] for k in REVIEW_FIELDS}
    if not fields["dispatch_date"]:
        fields["dispatch_date"] = fields["notice_date"]
    return fields


def apply_corrections(fields: dict, corrections: dict) -> tuple[dict, list[str]]:
    """Returns the confirmed fields and the names of corrected fields. Dates are ISO."""
    confirmed = dict(fields)
    changed = []
    for key, value in (corrections or {}).items():
        if key not in REVIEW_FIELDS:
            continue
        if key in DATE_FIELDS and value:
            value = date.fromisoformat(str(value)).isoformat()
        if key == "legal_remedy_status" and value not in ("present", "missing", "unclear"):
            continue
        if confirmed.get(key) != value:
            confirmed[key] = value or None
            changed.append(key)
    return confirmed, sorted(changed)
