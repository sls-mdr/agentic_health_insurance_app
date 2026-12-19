"""UI labels (DE/EN). They set only the labels; the agent's answer language follows the
input-language rule in the graph. Confirmation texts come from ``appointments.texts``."""

from typing import Literal

UiLang = Literal["en", "de"]
UI_LANGS: tuple[UiLang, ...] = ("en", "de")

_LABELS: dict[str, dict[str, str]] = {
    "app.title": {"en": "Appointments in Hamburg", "de": "Arzttermine in Hamburg"},
    "app.caption": {
        "en": "Training project. All data is fictional.",
        "de": "Trainingsprojekt. Alle Daten sind erfunden.",
    },
    "side.person": {"en": "Person", "de": "Person"},
    "side.tone": {"en": "Tone", "de": "Ton"},
    "side.ui_lang": {"en": "UI language", "de": "Sprache der Oberfläche"},
    "side.nav": {"en": "Navigation", "de": "Navigation"},
    "side.new_chat": {"en": "New conversation", "de": "Neues Gespräch"},
    "tone.formal": {"en": "Formal", "de": "Förmlich"},
    "tone.friendly": {"en": "Friendly", "de": "Freundlich"},
    "tone.concise": {"en": "Concise", "de": "Knapp"},
    "lang.en": {"en": "English", "de": "Englisch"},
    "lang.de": {"en": "German", "de": "Deutsch"},
    "nav.chat": {"en": "Chat", "de": "Chat"},
    "nav.memory": {"en": "What I remember", "de": "Was ich mir merke"},
    "nav.bookings": {"en": "My appointments", "de": "Meine Termine"},
    "nav.help": {"en": "Help", "de": "Hilfe"},
    "nav.developer": {"en": "Developer settings", "de": "Entwickler-Einstellungen"},
    # chat
    "chat.placeholder": {
        "en": "Ask for a doctor's appointment ...",
        "de": "Fragen Sie nach einem Arzttermin ...",
    },
    "chat.no_key": {
        "en": "No OPENROUTER_API_KEY is set. Add it to .env and restart the app to chat.",
        "de": "Es ist kein OPENROUTER_API_KEY gesetzt. Tragen Sie ihn in .env ein und "
        "starten Sie die App neu, um zu chatten.",
    },
    "chat.pending": {
        "en": "Please answer the open confirmation first.",
        "de": "Bitte beantworten Sie zuerst die offene Bestätigung.",
    },
    "chat.show_confirmation": {"en": "Show confirmation", "de": "Bestätigung anzeigen"},
    "chat.cost": {
        "en": "Cost: ${cost:.4f} · {inp} tokens in / {out} out",
        "de": "Kosten: {cost:.4f} $ · {inp} Tokens rein / {out} raus",
    },
    "chat.error": {
        "en": "Something went wrong. Please try again.",
        "de": "Etwas ist schiefgelaufen. Bitte versuchen Sie es erneut.",
    },
    "chat.resume_timeout": {
        "en": "This is taking longer than expected. The action may still complete: please "
        "check 'My appointments' in a moment.",
        "de": "Das dauert länger als erwartet. Die Aktion kann noch ausgeführt werden: "
        "Bitte prüfen Sie gleich 'Meine Termine'.",
    },
    "guard.empty": {"en": "Please enter a message.", "de": "Bitte geben Sie eine Nachricht ein."},
    "guard.too_long": {
        "en": "Your message is too long (at most 2000 characters).",
        "de": "Ihre Nachricht ist zu lang (höchstens 2000 Zeichen).",
    },
    "guard.injection": {
        "en": "I can't process this message. Please ask about appointments.",
        "de": "Diese Nachricht kann ich nicht verarbeiten. Bitte fragen Sie nach Terminen.",
    },
    "confirm.title": {"en": "Please confirm", "de": "Bitte bestätigen"},
    "confirm.approve": {"en": "Yes, go ahead", "de": "Ja, ausführen"},
    "confirm.reject": {"en": "No", "de": "Nein"},
    "card.error": {"en": "Error: {code}", "de": "Fehler: {code}"},
    "card.rejected": {"en": "Declined by you", "de": "Von Ihnen abgelehnt"},
    "card.booked": {"en": "Booked: {practice}, {when}", "de": "Gebucht: {practice}, {when}"},
    "card.cancelled": {
        "en": "Cancelled: {practice}, {when}",
        "de": "Storniert: {practice}, {when}",
    },
    "card.fact_saved": {"en": "Remembered: {fact}", "de": "Gemerkt: {fact}"},
    "card.fact_revoked": {"en": "Forgotten: {fact}", "de": "Vergessen: {fact}"},
    "card.needs_start": {
        "en": "Start location needed (home or work)",
        "de": "Startort nötig (Wohnung oder Arbeit)",
    },
    "tool.get_profile_context": {"en": "Profile loaded", "de": "Profil geladen"},
    "tool.search_practices": {"en": "Practices found", "de": "Praxen gefunden"},
    "tool.calculate_travel_options": {"en": "Travel times", "de": "Fahrzeiten"},
    "tool.search_appointments": {"en": "Free appointments", "de": "Freie Termine"},
    "tool.book_appointment": {"en": "Booking", "de": "Buchung"},
    "tool.cancel_appointment": {"en": "Cancellation", "de": "Stornierung"},
    "tool.save_profile_fact": {"en": "Profile fact", "de": "Profilfakt"},
    "col.id": {"en": "ID", "de": "ID"},
    "col.name": {"en": "Name", "de": "Name"},
    "col.district": {"en": "District", "de": "Stadtteil"},
    "col.languages": {"en": "Languages", "de": "Sprachen"},
    "col.accessible": {"en": "Barrier-free", "de": "Barrierefrei"},
    "col.known": {"en": "Visited before", "de": "Schon besucht"},
    "col.km": {"en": "km", "de": "km"},
    "col.practice": {"en": "Practice", "de": "Praxis"},
    "col.when": {"en": "When", "de": "Wann"},
    "col.mode": {"en": "Mode", "de": "Verkehrsmittel"},
    "col.status": {"en": "Status", "de": "Status"},
    "col.minutes": {"en": "Minutes", "de": "Minuten"},
    "col.transfers": {"en": "Transfers", "de": "Umstiege"},
    # memory
    "memory.title": {"en": "What I remember", "de": "Was ich mir merke"},
    "memory.empty": {"en": "Nothing is stored.", "de": "Es ist nichts gespeichert."},
    "memory.since": {"en": "since {date} ({source})", "de": "seit {date} ({source})"},
    "memory.forget": {"en": "Forget", "de": "Vergessen"},
    "memory.history": {"en": "History", "de": "Verlauf"},
    "memory.forgotten": {"en": "Forgotten.", "de": "Vergessen."},
    "memory.stale": {
        "en": "The fact has changed in the meantime. Nothing was deleted.",
        "de": "Der Fakt hat sich inzwischen geändert. Es wurde nichts gelöscht.",
    },
    "memory.col.value": {"en": "Value", "de": "Wert"},
    "memory.col.from": {"en": "Valid from", "de": "Gültig ab"},
    "memory.col.to": {"en": "Valid to", "de": "Gültig bis"},
    "memory.col.source": {"en": "Source", "de": "Quelle"},
    "source.master_data": {"en": "master data", "de": "Stammdaten"},
    "source.conversation": {"en": "conversation", "de": "Gespräch"},
    # bookings
    "bookings.title": {"en": "My appointments", "de": "Meine Termine"},
    "bookings.empty": {"en": "No appointments yet.", "de": "Noch keine Termine."},
    "bookings.cancel": {"en": "Cancel", "de": "Stornieren"},
    "bookings.cancelled": {"en": "cancelled", "de": "storniert"},
    "bookings.done": {"en": "The appointment is cancelled.", "de": "Der Termin ist storniert."},
    "bookings.not_possible": {
        "en": "This appointment can't be cancelled ({code}).",
        "de": "Dieser Termin kann nicht storniert werden ({code}).",
    },
    # developer
    "dev.title": {"en": "Developer settings", "de": "Entwickler-Einstellungen"},
    "dev.note": {
        "en": "Any change here starts a new conversation.",
        "de": "Jede Änderung hier startet ein neues Gespräch.",
    },
    "dev.model": {"en": "Model", "de": "Modell"},
    "dev.temperature": {"en": "Temperature", "de": "Temperatur"},
    "dev.max_tokens": {"en": "Max tokens", "de": "Max. Tokens"},
    "dev.tools": {"en": "Tools", "de": "Tools"},
    "dev.feedback": {"en": "Feedback", "de": "Bewertungen"},
    "dev.feedback_none": {"en": "No ratings yet.", "de": "Noch keine Bewertungen."},
    "dev.feedback_summary": {
        "en": "{count} ratings, {share:.0%} positive",
        "de": "{count} Bewertungen, {share:.0%} positiv",
    },
    "dev.costs": {"en": "Costs (this browser session)", "de": "Kosten (diese Browser-Sitzung)"},
    "dev.costs_value": {
        "en": "${cost:.4f} · {inp} tokens in / {out} out",
        "de": "{cost:.4f} $ · {inp} Tokens rein / {out} raus",
    },
    "dev.tracing": {"en": "LangSmith tracing", "de": "LangSmith-Tracing"},
    "dev.tracing_on": {"en": "Tracing: on", "de": "Tracing: an"},
    "dev.tracing_off": {
        "en": "Tracing: off / not configured",
        "de": "Tracing: aus / nicht konfiguriert",
    },
    "dev.thread": {"en": "Thread: {thread}", "de": "Thread: {thread}"},
    # help
    "help.title": {"en": "Help", "de": "Hilfe"},
    "help.intro": {
        "en": "Click a sentence to send it to the chat.",
        "de": "Klicken Sie auf einen Satz, um ihn in den Chat zu schicken.",
    },
}

HELP_EXAMPLES: dict[UiLang, list[str]] = {
    "en": [
        "I need an appointment with a GP next week.",
        "Find a dermatologist near my work.",
        "Which GP practices speak English?",
        "How long does it take me to get there by bike?",
        "I don't have a car anymore.",
        "Please cancel my next appointment.",
    ],
    "de": [
        "Ich brauche nächste Woche einen Termin beim Hausarzt.",
        "Such mir eine Hautärztin in der Nähe meiner Arbeit.",
        "Welche Orthopäden sind barrierefrei?",
        "Wie lange brauche ich mit dem Fahrrad dorthin?",
        "Ich habe kein Auto mehr.",
        "Bitte storniere meinen nächsten Termin.",
    ],
}


def ui(key: str, lang: UiLang, **params: object) -> str:
    """Label in the UI language; an unknown key raises KeyError."""
    text = _LABELS[key][lang]
    return text.format(**params) if params else text
