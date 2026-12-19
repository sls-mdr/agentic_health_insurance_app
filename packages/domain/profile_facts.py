"""Deterministic detection of profile facts in a person's own message (no model, no cloud).

Only statements about the person themself count: every pattern needs a first-person word
in the same clause, so "Meine Mutter hat kein Auto" yields nothing."""

import re

_CLAUSE = re.compile(r"[.!?;,\n]+")
_SELF = re.compile(r"\b(ich|mich|mir)\b", re.IGNORECASE)
_NO_CAR = re.compile(r"\bkein(?:e|en)?\s+(?:eigenes\s+)?(?:auto|pkw|wagen)\b", re.IGNORECASE)
_HAS_CAR = re.compile(r"\b(?:ein|mein|ein\s+eigenes)\s+(?:auto|pkw|wagen)\b", re.IGNORECASE)
_HAS_VERB = re.compile(r"\b(habe|besitze|fahre)\b", re.IGNORECASE)
_CONTACT = re.compile(r"\b(anruf\w*|rufen|erreich\w*|melde\w*|kontaktier\w*)\b", re.IGNORECASE)
_MORNING = re.compile(r"\b(vormittags?|morgens)\b", re.IGNORECASE)
_AFTERNOON = re.compile(r"\b(nachmittags?)\b", re.IGNORECASE)


def detect_fact(text: str) -> tuple[str, str] | None:
    """(key, value) for has_car ("true"/"false") or preferred_contact_time
    ("morning"/"afternoon"), else None. has_car wins when a message holds both."""
    found: list[tuple[str, str]] = []
    for clause in _CLAUSE.split(text):
        if not _SELF.search(clause):
            continue
        if _NO_CAR.search(clause):
            found.append(("has_car", "false"))
        elif _HAS_CAR.search(clause) and _HAS_VERB.search(clause):
            found.append(("has_car", "true"))
        elif _CONTACT.search(clause):
            if _MORNING.search(clause):
                found.append(("preferred_contact_time", "morning"))
            elif _AFTERNOON.search(clause):
                found.append(("preferred_contact_time", "afternoon"))
    found.sort(key=lambda f: f[0] != "has_car")
    return found[0] if found else None
