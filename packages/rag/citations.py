import re

from pydantic import BaseModel

from rag.models import Source

_MARKER = re.compile(r"\s?\[(\d+(?:\s*,\s*\d+)*)\]")


class CitationCheck(BaseModel):
    answer: str
    cited: list[int]
    removed: list[int]


def validate_citations(answer: str, sources: list[Source]) -> CitationCheck:
    """Keep [n] markers that point to a known source; drop the rest."""
    known = {s.number for s in sources}
    cited: list[int] = []
    removed: list[int] = []

    def fix(m: re.Match) -> str:
        numbers = [int(x) for x in re.split(r"\s*,\s*", m[1])]
        keep = [n for n in numbers if n in known]
        removed.extend(n for n in numbers if n not in known)
        cited.extend(n for n in keep if n not in cited)
        if not keep:
            return ""
        lead = " " if m[0].startswith(" ") else ""
        return f"{lead}[{', '.join(map(str, keep))}]"

    text = _MARKER.sub(fix, answer)
    text = re.sub(r" {2,}", " ", text)
    return CitationCheck(answer=text, cited=cited, removed=removed)


def select_displayed_sources(sources: list[Source], cited: list[int]) -> list[Source]:
    shown = [s for s in sources if s.number in cited]
    return shown or list(sources)
