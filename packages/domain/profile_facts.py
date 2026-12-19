"""Deterministic detection of profile facts in a person's own message (no model, no cloud).

Only statements about the person themself count: every pattern needs a first-person word
in the same clause, so "Meine Mutter hat kein Auto" yields nothing."""

import re

_CLAUSE = re.compile(r"([^.!?;,\n]+)([.!?;,\n]*)")
_SELF = re.compile(r"\b(ich|mich|mir)\b", re.IGNORECASE)
_POSSESSION = re.compile(r"\b(habe|hab|besitze)\b", re.IGNORECASE)
_VERB_FIRST = re.compile(r"^\s*(habe|hab|besitze|haben|hast|hat)\b", re.IGNORECASE)
_NO_CAR = re.compile(r"\bkein(?:e|en)?\s+(?:eigenes\s+)?(?:auto|pkw|wagen)\b(.*)$",
                     re.IGNORECASE)
_HAS_CAR = re.compile(r"\b(?:ein|mein|ein\s+eigenes)\s+(?:auto|pkw|wagen)\b(.*)$",
                      re.IGNORECASE)
# a participle after the noun ("Auto verkauft/gesehen") means this is not a plain statement
_PARTICIPLE = re.compile(r"\b(ge\w{2,}(?:t|en)|ver\w+(?:t|en)|ab\w*(?:t|en)|\w+iert)\b",
                         re.IGNORECASE)
_NOT = re.compile(r"\b(nicht|nie|niemals)\b", re.IGNORECASE)
_NEGATION = re.compile(r"\b(nicht|nie|niemals|kein\w*)\b", re.IGNORECASE)
_CONTACT = re.compile(r"\b(anruf\w*|rufen|erreich\w*|melde\w*|kontaktier\w*)\b", re.IGNORECASE)
_MORNING = re.compile(r"\b(vormittags?|morgens)\b", re.IGNORECASE)
_AFTERNOON = re.compile(r"\b(nachmittags?)\b", re.IGNORECASE)


def _car(clause: str) -> str | None:
    """has_car value of one clause, only for a plain possession statement with haben or
    besitzen (not needing, driving, selling or seeing a car)."""
    if _NOT.search(clause) or not _POSSESSION.search(clause):
        return None
    for pattern, value in ((_NO_CAR, "false"), (_HAS_CAR, "true")):
        m = pattern.search(clause)
        if m:
            return None if _PARTICIPLE.search(m.group(1)) else value
    return None


def detect_fact(text: str) -> tuple[str, str] | None:
    """(key, value) for has_car ("true"/"false") or preferred_contact_time
    ("morning"/"afternoon"), else None. has_car wins when a message holds both.
    Questions, negated and non-plain statements yield nothing."""
    found: list[tuple[str, str]] = []
    # a sentence ending in "?" is a question, whatever its clauses say
    statements = [p for p in re.split(r"(?<=[.!?\n])", text) if not p.rstrip().endswith("?")]
    for m in _CLAUSE.finditer(" ".join(statements)):
        clause = m.group(1)
        if _VERB_FIRST.match(clause) or not _SELF.search(clause):
            continue
        car = _car(clause)
        if car:
            found.append(("has_car", car))
        elif _CONTACT.search(clause) and not _NEGATION.search(clause):
            if _MORNING.search(clause):
                found.append(("preferred_contact_time", "morning"))
            elif _AFTERNOON.search(clause):
                found.append(("preferred_contact_time", "afternoon"))
    found.sort(key=lambda f: f[0] != "has_car")
    return found[0] if found else None
