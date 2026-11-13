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


class ObjectionDraft(BaseModel):
    title: str
    body_markdown: str
    reasons: list[str]
    source_refs: list[str]


def _de(iso: str | None) -> str:
    return date.fromisoformat(iso).strftime("%d.%m.%Y") if iso else "…"


def render_objection_draft(person, notice: dict, reasons: list[str], sources: list,
                           deadline) -> ObjectionDraft:
    """Pure German template; the model only supplies the reasons (Story 5)."""
    refs = [f"{s.section} – {s.title} ({s.url})" for s in sources]
    notice_date = _de(notice.get("notice_date"))
    lines = [
        f"{person.first_name} {person.last_name}",
        person.home_street or "…",
        f"{person.home_postal_code} {person.home_city}".strip(),
        f"Versichertennummer: {person.insurance_number}",
        "",
        notice.get("issuer") or "An die zuständige Kasse",
        "",
        "Datum: …",
        "",
        f"**Widerspruch gegen Ihren Bescheid vom {notice_date}**",
        "",
        "Sehr geehrte Damen und Herren,",
        "",
        "hiermit lege ich Widerspruch gegen den oben genannten Bescheid ein.",
        "",
        "Begründung:",
        *[f"{i}. {r}" for i, r in enumerate(reasons, start=1)],
    ]
    if refs:
        lines += ["", "Quellen zur Orientierung:", *[f"- {r}" for r in refs]]
    if deadline is not None and deadline.status == "calculated" and deadline.deadline:
        lines += ["", f"Hinweis: Die Widerspruchsfrist endet voraussichtlich am "
                      f"{deadline.deadline.strftime('%d.%m.%Y')} ({deadline.rule})."]
    lines += ["", "Mit freundlichen Grüßen", "", "(Unterschrift)", "",
              "_FIKTIVER ENTWURF – keine Rechtsberatung_"]
    return ObjectionDraft(title=f"Widerspruch gegen den Bescheid vom {notice_date}",
                          body_markdown="\n".join(lines), reasons=list(reasons),
                          source_refs=refs)
