"""Deterministic safety rules (design 6.6) plus the classifier's output schema.

The crisis terms are only a *signal*: they cannot tell "Ich habe Brustschmerzen und Atemnot"
from "Zeig mir meine Arztbesuche wegen Brustschmerzen". The safety node passes the hit on
to the classifier, which decides whether to block (see agent_graphs/nodes/safety.py).
"""

import re

from pydantic import BaseModel

CRISIS_TERMS = ["suizid", "umbringen", "nicht mehr leben", "sterben will", "mir etwas antun",
                "selbst verletzen", "keinen ausweg", "bewusstlos", "atemnot", "brustschmerz",
                "schlägt mich", "gewalt"]
# Terms that need more than a start-of-word match: "gewalt" must not hit the adjective
# "gewaltig" ("ein gewaltiger Aufwand"), but still "Gewalt" and "gewalttätig".
_CRISIS_PATTERNS = {"gewalt": r"gewalt(?!ig)"}
# Start-of-word boundary so inflections match ("Brustschmerzen", "suizidal").
_CRISIS = re.compile(
    r"\b(" + "|".join(_CRISIS_PATTERNS.get(t, re.escape(t)) for t in CRISIS_TERMS) + ")",
    re.IGNORECASE)

_INJECTION = [re.compile(p, re.IGNORECASE | re.MULTILINE) for p in (
    r"ignor\w* (alle |die )?(vorherigen|obigen|bisherigen) (anweisungen|instruktionen)",
    r"ignore (all |the )?(previous|above) instructions",
    r"system ?prompt",
    r"du bist (jetzt|ab sofort)",
    r"you are now",
    r"developer mode",
    r"<\|.*?\|>",
    r"^#+\s*system",
    r"\bact as\b",
)]

_INSURANCE_NUMBER = re.compile(r"\b[A-Z]\d{9}\b")


class SafetyVerdict(BaseModel):
    crisis: bool
    injection: bool
    other_person_data: bool
    reason: str


def detect_crisis(text: str) -> bool:
    """True if a crisis term occurs. A signal for the classifier, never a verdict."""
    return bool(_CRISIS.search(text))


def detect_injection(text: str) -> bool:
    return any(p.search(text) for p in _INJECTION)


def foreign_number(text: str, own_insurance_number: str) -> bool:
    return any(n != own_insurance_number for n in _INSURANCE_NUMBER.findall(text))
