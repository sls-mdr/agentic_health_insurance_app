"""Keyword search (BM25) for the hybrid retrieval (Spec 5.7, Phase 4).

Embeddings find meaning ("Wie lange habe ich Zeit?" → § 84 SGG), but they are weak on exact
references: "§ 84 SGG" and "§ 86 SGG" embed almost alike. BM25 scores exact tokens, and a
rare token like a paragraph number weighs a lot. The retrieve node fuses both result lists
with Reciprocal Rank Fusion, so neither score scale has to be calibrated against the other.

Legal references get extra tokens, so "§ 84 SGG", "§84 SGG" and "Paragraf 84 SGG" all match
the chunk with section "§ 84 Abs. 1 SGG":
    §84, §84sgg, §84abs1sgg
"""

import math
import re
from collections import Counter
from dataclasses import dataclass

_TOKEN = re.compile(r"\w+", re.UNICODE)
_REFERENCE = re.compile(
    r"(?:§|paragraph|paragraf)\s*(\d+[a-z]?)\b"
    r"(?:\s*abs(?:atz|\.)?\s*(\d+))?"
    r"(?:\s*(?:nr\.?|satz)\s*\d+)*"
    r"(?:\s*hinweis)?"
    r"(?:\s*(sgb\s*[ivx]+\b|sgg\b|bgb\b|zpo\b|vwgo\b))?",
    re.IGNORECASE)
# Frequent German function words. They carry no topic and would only add noise.
STOPWORDS = frozenset("""
aber alle als also am an auch auf aus bei bin bis da damit dann das dass dem den der des die
dies diese dieser du durch ein eine einem einen einer eines er es für hat habe haben ich ihr
im in ist ja kann man mein meine mit muss nach nicht noch nur ob oder sich sie sind so über
um und uns von vor war was wenn wer wie wir wird zu zum zur
""".split())


def reference_tokens(text: str) -> list[str]:
    """§-references as single tokens, e.g. "§ 7a SGB XI" → §7a, §7asgbxi."""
    out = []
    for number, absatz, law in _REFERENCE.findall(text):
        number = number.lower()
        law = re.sub(r"\s+", "", law.lower())
        out.append(f"§{number}")
        if law:
            out.append(f"§{number}{law}")
            if absatz:
                out.append(f"§{number}abs{absatz}{law}")
    return out


def tokenize(text: str) -> list[str]:
    words = [w for w in _TOKEN.findall(text.lower()) if w not in STOPWORDS]
    return words + reference_tokens(text)


@dataclass
class KeywordDoc:
    chunk_id: str
    text: str
    metadata: dict


# A reference token in the query ("§84abs1sgg") names exactly what the person wants. It
# counts this many times as much as a plain word, so a long Absatz that is the reference
# beats a short one that only shares the paragraph number (BM25 favours short chunks).
REFERENCE_WEIGHT = 3.0


class BM25Index:
    """Okapi BM25 (k1 = 1.5, b = 0.75, the common defaults) over one collection."""

    def __init__(self, docs: list[KeywordDoc], k1: float = 1.5, b: float = 0.75,
                 reference_weight: float = REFERENCE_WEIGHT) -> None:
        self.docs = docs
        self.k1, self.b = k1, b
        self.reference_weight = reference_weight
        self._tf = [Counter(tokenize(d.text)) for d in docs]
        self._len = [sum(tf.values()) for tf in self._tf]
        self._avg = (sum(self._len) / len(docs)) if docs else 0.0
        df: Counter[str] = Counter()
        for tf in self._tf:
            df.update(tf.keys())
        n = len(docs)
        self._idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}

    def search(self, query: str, k: int, where: dict | None = None) -> list[tuple[int, float]]:
        """Top k (doc index, score) with score > 0. `where` supports {"field": value}."""
        terms = [t for t in set(tokenize(query)) if t in self._idf]
        if not terms:
            return []
        scored = []
        for i, tf in enumerate(self._tf):
            if where and any(self.docs[i].metadata.get(f) != v for f, v in where.items()):
                continue
            norm = self.k1 * (1 - self.b + self.b * self._len[i] / self._avg)
            score = sum((self.reference_weight if t.startswith("§") else 1.0)
                        * self._idf[t] * tf[t] * (self.k1 + 1) / (tf[t] + norm)
                        for t in terms if t in tf)
            if score > 0:
                scored.append((i, score))
        scored.sort(key=lambda x: x[1], reverse=True)
        return scored[:k]
