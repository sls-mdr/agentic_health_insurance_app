import re
import unicodedata

from appointments.models import Lang

SPECIALTIES: dict[str, dict[Lang, str]] = {
    "general_practice": {"de": "Allgemeinmedizin", "en": "General practice"},
    "orthopedics": {"de": "Orthopädie", "en": "Orthopedics"},
    "dermatology": {"de": "Dermatologie", "en": "Dermatology"},
    "ent": {"de": "Hals-Nasen-Ohren-Heilkunde", "en": "ENT"},
    "ophthalmology": {"de": "Augenheilkunde", "en": "Ophthalmology"},
    "gynecology": {"de": "Gynäkologie", "en": "Gynecology"},
}

_SYNONYMS: dict[str, tuple[str, ...]] = {
    "general_practice": (
        "hausarzt",
        "hausaerztin",
        "hausarztpraxis",
        "allgemeinmedizin",
        "allgemeinarzt",
        "allgemeinaerztin",
        "gp",
        "general practitioner",
        "general practice",
        "family doctor",
        "family physician",
    ),
    "orthopedics": (
        "orthopaede",
        "orthopaedin",
        "orthopaedie",
        "orthopedist",
        "orthopedics",
        "orthopaedic",
        "orthopedic",
    ),
    "dermatology": (
        "hautarzt",
        "hautaerztin",
        "dermatologe",
        "dermatologin",
        "dermatologie",
        "dermatologist",
        "dermatology",
    ),
    "ent": (
        "hno",
        "ent",
        "hals-nasen-ohren",
        "hals nasen ohren",
        "ear nose and throat",
        "ear, nose and throat",
    ),
    "ophthalmology": (
        "augenarzt",
        "augenaerztin",
        "augenheilkunde",
        "eye doctor",
        "ophthalmologist",
        "ophthalmology",
    ),
    "gynecology": (
        "frauenarzt",
        "frauenaerztin",
        "gynaekologe",
        "gynaekologin",
        "gynaekologie",
        "gynecologist",
        "gynecology",
        "gynaecologist",
    ),
}


def _norm(text: str) -> str:
    text = text.lower().strip()
    for a, b in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss")):
        text = text.replace(a, b)
    text = unicodedata.normalize("NFKD", text)
    return "".join(c for c in text if not unicodedata.combining(c))


def match_specialty(text: str) -> str | None:
    norm = _norm(text)
    # the canonical keys (listed in the unknown_specialty error) must always match
    if norm.replace(" ", "_") in SPECIALTIES:
        return norm.replace(" ", "_")
    norm = norm.replace("_", " ")
    for key, words in _SYNONYMS.items():
        for w in words:
            if re.search(rf"(?<![a-z]){re.escape(w)}(?![a-z])", norm) or (len(w) > 4 and w in norm):
                return key
    return None
