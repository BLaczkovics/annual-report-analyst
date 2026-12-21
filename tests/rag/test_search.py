"""Passages are found by meaning and by exact words, and both lists count the same."""

import pytest

from analyst.rag.search import by_words, combine, terms
from analyst.types import Passage

pytestmark = pytest.mark.req("RAG-6")


def passage(number: int, text: str, section: str = "") -> Passage:
    return Passage(
        id=f"p{number}", company="MOL", report="MOL annual report 2025", year=2025, kind="notes",
        section=section, text=text, page_pdf=number, page_printed=number, score=0.5,
    )  # fmt: skip


def ids(found: list[Passage]) -> list[str]:
    return [p.id for p in found]


def test_terms_ignore_case_plural_and_small_words() -> None:
    assert terms("What are the Levies of MOL's taxes?") == ["levie", "mol", "taxe"]
    assert terms("class loss gas") == ["class", "loss", "gas"], "these are not plurals"


def test_rare_word_counts_more_than_a_common_one() -> None:
    found = [
        passage(1, "the group and the group and the group"),
        passage(2, "covenants of the group"),
        passage(3, "the group"),
    ]
    assert ids(by_words("group covenant", found))[0] == "p2"


def test_heading_counts_as_text() -> None:
    found = [passage(1, "balances at the end of the year"), passage(2, "balances", "Related party")]
    assert ids(by_words("related party", found)) == ["p2"], "passages without any word are left out"


def test_passage_found_both_ways_comes_first() -> None:
    a, b, c, d = (passage(n, "x") for n in range(4))
    assert ids(combine([a, b, c], [d, b], limit=3)) == ["p1", "p0", "p3"]


def test_word_search_saves_what_search_by_meaning_puts_last() -> None:
    far = passage(99, "margin calls on derivatives")
    by_meaning = [*(passage(n, "cash flow of the year") for n in range(50)), far]
    found = combine(by_meaning, by_words("Did margin calls matter?", by_meaning), limit=20)
    assert found[0].id == "p99"
    assert len(found) == 20


def test_order_is_the_same_every_time() -> None:
    same = [passage(n, "cash") for n in (3, 1, 2)]
    assert ids(by_words("cash", same)) == ["p1", "p2", "p3"]


def test_question_without_words_finds_nothing() -> None:
    assert by_words("what is it?", [passage(1, "cash")]) == []


@pytest.mark.req("RAG-6")
def test_rare_words_count_more_and_long_passages_less() -> None:
    common = [passage(number, "gas price and gas supply") for number in range(5)]
    rare, long = passage(10, "margin call"), passage(11, "margin call " + "other " * 200)
    assert by_words("gas margin", [*common, rare])[0] == rare
    assert by_words("margin", [long, rare, *common]) == [rare, long]
