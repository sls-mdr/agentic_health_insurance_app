import pytest

from rag.keyword import BM25Index, KeywordDoc, reference_tokens, tokenize

pytestmark = pytest.mark.unit


@pytest.mark.parametrize("text,expected", [
    ("§ 84 SGG", ["§84", "§84sgg"]),
    ("§84 SGG", ["§84", "§84sgg"]),
    ("Paragraf 84 SGG", ["§84", "§84sgg"]),
    ("§ 84 Abs. 1 SGG", ["§84", "§84sgg", "§84abs1sgg"]),
    ("§ 7a SGB XI", ["§7a", "§7asgbxi"]),
    ("§ 37 SGB X", ["§37", "§37sgbx"]),
    ("§ 14 Abs. 2 Nr. 1 SGB XI", ["§14", "§14sgbxi", "§14abs2sgbxi"]),
    ("§ 45b Hinweis SGB XI", ["§45b", "§45bsgbxi"]),
    ("Was regelt § 66?", ["§66"]),
])
def test_reference_tokens(text, expected):
    assert reference_tokens(text) == expected


def test_sgb_x_and_xi_stay_apart():
    assert "§37sgbx" in reference_tokens("§ 37 SGB X")
    assert "§37sgbx" not in reference_tokens("§ 37 SGB XI")


def test_stopwords_dropped():
    assert tokenize("Wie lange habe ich Zeit?") == ["lange", "zeit"]


def _doc(cid, section, text, lang="de"):
    return KeywordDoc(cid, f"{section}\n{text}", {"section": section, "lang": lang})


DOCS = [
    _doc("sgg84", "§ 84 Abs. 1 SGG", "## § 84 Widerspruchsfrist (SGG)\n(1) Der Widerspruch "
         "ist binnen eines Monats, nachdem der Verwaltungsakt bekannt gegeben worden ist, "
         "einzureichen."),
    _doc("sgg86", "§ 86 SGG", "## § 86 Neuer Verwaltungsakt (SGG)\nWird während des Vorverfahrens "
         "der Verwaltungsakt abgeändert, so wird auch der neue Verwaltungsakt Gegenstand."),
    _doc("sgg66", "§ 66 Abs. 1 SGG", "## § 66 Rechtsbehelfsbelehrung (SGG)\n(1) Die Frist für ein "
         "Rechtsmittel beginnt nur, wenn der Beteiligte belehrt worden ist."),
    _doc("sgb11_37", "§ 37 Abs. 1 SGB XI", "## § 37 Pflegegeld (SGB XI)\n(1) Pflegebedürftige "
         "können anstelle der häuslichen Pflegehilfe ein Pflegegeld beantragen."),
    _doc("sgb10_37", "§ 37 Abs. 2 SGB X", "## § 37 Bekanntgabe des Verwaltungsaktes (SGB X)\n(2) "
         "Ein schriftlicher Verwaltungsakt gilt am vierten Tag nach der Aufgabe als bekannt."),
]


@pytest.mark.parametrize("query,first", [
    ("§ 84 SGG", "sgg84"),
    ("Was steht in § 66 SGG?", "sgg66"),
    ("§ 37 SGB X", "sgb10_37"),
    ("§ 37 SGB XI", "sgb11_37"),
    ("Pflegegeld beantragen", "sgb11_37"),
])
def test_exact_reference_ranks_first(query, first):
    index = BM25Index(DOCS)
    assert DOCS[index.search(query, 3)[0][0]].chunk_id == first


def test_where_filter_and_no_match():
    docs = [*DOCS, _doc("en", "§ 84 SGG", "objection period", lang="en")]
    index = BM25Index(docs)
    hits = index.search("§ 84 SGG", 10, where={"lang": "de"})
    assert all(docs[i].metadata["lang"] == "de" for i, _ in hits)
    assert index.search("Fußballweltmeisterschaft", 5) == []


def test_reference_beats_a_shorter_chunk_with_the_same_paragraph():
    """BM25 favours short chunks; the reference weight keeps the named Absatz on top."""
    long_text = "(2) Wird dem Widerspruch nicht abgeholfen, so erlässt den Widerspruchsbescheid " \
        + "die nächsthöhere Behörde oder die Behörde, die den Verwaltungsakt erlassen hat. " * 6
    docs = [_doc("abs1", "§ 85 Abs. 1 SGG", "(1) Ist der Widerspruch begründet, wird abgeholfen."),
            _doc("abs2", "§ 85 Abs. 2 SGG", long_text)]
    index = BM25Index(docs)
    assert docs[index.search("§ 85 Abs. 2 SGG", 2)[0][0]].chunk_id == "abs2"
