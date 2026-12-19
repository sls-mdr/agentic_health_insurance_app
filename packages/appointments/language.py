"""Deterministic DE/EN language detection and per-turn language choice (stdlib only)."""

import re
from functools import cache

from appointments.models import Lang

MIN_WORDS = 3
THRESHOLD = 0.75

_WORD = re.compile(r"[^\W\d_]+")
_DE = frozenset(
    "ich bin du sie wir ihr er es ein eine einen einem einer der die das den dem des und oder "
    "aber nicht kein keine mit für von zu zum zur bei nach auf am im in ist sind war habe "
    "haben hat möchte brauche brauchen kann können mir mich mein meine bitte danke ja nein "
    "wie was wann wo welche welcher einen termin dann auch noch schon nur sehr gern gerne "
    "morgen heute uhr beim vom ins über wegen wäre würde hätte".split()
)
_EN = frozenset(
    "i am you he she we they it a an the and or but not no with for from to at on in is are "
    "was have has had want need would like can could me my mine please thanks thank yes how "
    "what when where which appointment then also still just very tomorrow today of by about "
    "this that there these do does did will shall should make book".split()
)
_DE_CHARS = frozenset("äöüß")


@cache
def detect_language(text: str) -> Lang | None:
    words = [w.lower() for w in _WORD.findall(text)]
    if len(words) < MIN_WORDS:
        return None
    de = sum(w in _DE for w in words) + 2 * sum(any(c in _DE_CHARS for c in w) for w in words)
    en = sum(w in _EN for w in words)
    total = de + en
    if total == 0:
        return None
    if de / total >= THRESHOLD:
        return "de"
    if en / total >= THRESHOLD:
        return "en"
    return None


def choose_language(
    current: str, last_clear: Lang | None, preferred: str | None
) -> tuple[Lang, Lang | None]:
    """Return (answer language, new last_clear). Order: input, last clear, preference, de."""
    detected = detect_language(current)
    if detected is not None:
        return detected, detected
    if last_clear is not None:
        return last_clear, last_clear
    if preferred in ("de", "en"):
        return preferred, last_clear
    return "de", last_clear
