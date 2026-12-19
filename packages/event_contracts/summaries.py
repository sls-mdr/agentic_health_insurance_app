"""German one-line summaries for events, so people can read them in Kafbat UI.

Only payload fields from SAFE_FIELDS are ever put into a text: IDs, counts, status values,
sources, roles and tool names. Personal data (names, phone numbers, insurance numbers,
message texts, callback topics, confirmation texts) is never part of a summary.
"""

import string
from typing import Any

SAFE_FIELDS: frozenset[str] = frozenset({
    # references and classifications
    "callback_id", "contact_point_id", "preferred_time", "document_id", "case_id", "kind",
    "change_id", "field",
    "source", "code", "reason", "rule", "status", "collection", "care_role", "node",
    "use_case", "tool_name", "legal_remedy_status", "model", "purpose", "model_intent",
    # counts, flags and measurements
    "chars", "blocked", "tool_results", "cited", "removed", "sufficient", "hits", "queries",
    "top_score", "filled", "steps", "sources", "reasons", "corrected_fields",
    "prompt_tokens", "completion_tokens", "cost_usd", "duration_ms", "confidence",
    "rewritten", "is_notice",
    # appointments (Story 3): IDs and fixed codes only
    "booking_id", "practice_id", "slot_id", "step", "specialty", "slot_count", "key",
    "action", "fact_id",
})

TEMPLATES: dict[str, str] = {
    # customer-interactions
    "customer.message.received": "Nachricht der Person empfangen ({chars} Zeichen)",
    "assistant.response.sent": "Antwort gesendet ({chars} Zeichen, Tool-Ergebnisse: "
                               "{tool_results})",
    "action.confirmation.requested": "Bestätigung angefragt: {kind} ({tool_name})",
    "action.confirmation.granted": "Bestätigung erteilt: {kind}",
    "action.confirmation.rejected": "Bestätigung abgelehnt ({reason})",
    # agent-decisions
    "intent.benefit_history.detected": "Anliegen erkannt: Leistungsübersicht",
    "intent.notice_objection.detected": "Anliegen erkannt: Bescheid und Widerspruch",
    "intent.care_guidance.detected": "Anliegen erkannt: Pflegeberatung",
    "intent.master_data_change.detected": "Anliegen erkannt: Stammdaten ändern",
    "intent.appointment.detected": "Anliegen erkannt: Terminbuchung",
    "intent.later_phase.detected": "Anliegen erkannt: noch nicht verfügbar",
    "intent.unclear.detected": "Anliegen unklar",
    "model.usage.recorded": "Modellaufruf: {purpose} mit {model} ({prompt_tokens} + "
                            "{completion_tokens} Tokens)",
    "model.private.response.created": "Antwort mit privatem Modell erstellt "
                                      "({tool_results} Tool-Ergebnisse)",
    "rag.query.rewritten": "Frage für die Suche umformuliert",
    "rag.retrieval.completed": "Wissenssuche in {collection}: {hits} Treffer aus {queries} "
                               "Suchanfragen",
    "rag.context.graded": "Gefundene Quellen bewertet (ausreichend: {sufficient})",
    "rag.answer.created": "Antwort mit Quellen erstellt (zitiert: {cited})",
    "care.role.clarified": "Pflege: Rolle geklärt ({care_role})",
    "care.needs.collected": "Pflege: Situation erfasst",
    "care.knowledge.retrieved": "Pflege: Wissen abgerufen ({status})",
    "care.next_steps.created": "Pflege: nächste Schritte erstellt",
    "notice.analysis.requested": "Bescheid zur Analyse angefragt (Dokument {document_id})",
    "notice.content.extracted": "Bescheid ausgelesen (Rechtsbehelfsbelehrung: "
                                "{legal_remedy_status})",
    "deadline.calculated": "Widerspruchsfrist berechnet ({status}, {rule})",
    # tool-executions
    "tool.execution.requested": "Tool gestartet: {tool_name}",
    "tool.execution.completed": "Tool fertig: {tool_name} ({duration_ms} ms)",
    "tool.execution.failed": "Tool fehlgeschlagen: {tool_name}",
    "tool.execution.replayed": "Wiederholung erkannt: {tool_name} – nichts doppelt ausgeführt",
    "master_data.current.loaded": "Aktuelle Stammdaten geladen",
    "master_data.validation.completed": "Stammdaten geprüft: {field} ({status})",
    "profile.context.loaded": "Profil für die Terminsuche geladen",
    "appointment.search.requested": "Terminsuche gestartet ({step})",
    "appointment.search.completed": "Terminsuche fertig ({step}, freie Termine: {slot_count})",
    # domain-events
    "notice.data.confirmed": "Bescheid-Angaben von der Person bestätigt",
    "objection.draft.created": "Widerspruchsentwurf erstellt (noch nicht gespeichert)",
    "document.saved": "Dokument gespeichert: {kind} ({document_id})",
    "document.uploaded": "Dokument hochgeladen ({document_id})",
    "callback.requested": "Rückruf angefragt · Anlaufstelle {contact_point_id} · Wunschzeit "
                          "{preferred_time}",
    "master_data.change.requested": "Stammdatenänderung beauftragt: {field}",
    "master_data.changed": "Stammdaten geändert: {field} · Vorgang {change_id}",
    "appointment.booked": "Termin gebucht: {booking_id} · Praxis {practice_id}",
    "appointment.cancelled": "Termin storniert: {booking_id} · Praxis {practice_id}",
    "profile.fact.saved": "Profilfakt {action}: {key}",
    # security-events
    "input.validation.failed": "Eingabe abgelehnt ({code})",
    "security.crisis.detected": "Krisenhinweis erkannt ({source})",
    "security.crisis.hint_shown": "Krisenwort erkannt, Frage beantwortet, Hilfe-Hinweis gezeigt",
    "security.injection.detected": "Manipulationsversuch erkannt ({source})",
    "security.foreign_profile.denied": "Zugriff auf fremde Daten verweigert ({source})",
    "security.tool.denied": "Tool-Aufruf verweigert ({use_case})",
    "security.policy.violation": "Richtlinie verletzt ({node})",
}


# fixed codes shown in German (request_callback's preferred_time is morning|afternoon|any)
VALUE_LABELS: dict[str, dict[str, str]] = {
    "preferred_time": {"morning": "vormittags", "afternoon": "nachmittags", "any": "egal"},
    "field": {"address": "Adresse", "gender_entry": "Geschlechtseintrag",
              "insurance_status": "Versicherungsstatus"},
}


def _value(value: Any) -> str:
    if value is None or value == "":
        return "–"
    if isinstance(value, (list, tuple, set, dict)):
        return str(len(value))
    return str(value)


def describe(event_type: str, payload: dict[str, Any]) -> str:
    """One German sentence for the event, built only from SAFE_FIELDS."""
    template = TEMPLATES.get(event_type)
    if template is None:
        return f"Ereignis: {event_type}"
    try:
        names = {f for _, f, _, _ in string.Formatter().parse(template) if f}
        values = {n: _value(_label(n, payload.get(n))) if n in SAFE_FIELDS else "–"
                  for n in names}
        return template.format(**values)
    except Exception:  # a summary must never stop an event (or the chat turn) from going out
        return f"Ereignis: {event_type}"


def _label(field: str, value: Any) -> Any:
    labels = VALUE_LABELS.get(field)
    return labels.get(value, value) if labels and isinstance(value, str) else value
