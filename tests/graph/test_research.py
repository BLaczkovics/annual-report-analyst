"""The search module as a step of the main graph."""

from collections.abc import Sequence
from pathlib import Path

import pytest

from analyst.graph.build import Analyst
from analyst.llm import LLM, Call, InvalidAnswer
from analyst.plans import NarrativeStep
from analyst.rag.graph import Searcher
from analyst.store import Store
from analyst.tools import search_reports
from analyst.types import Passage, SearchResult
from analyst.ui.describe import describe

CALL = Call("", "", 0, 0, 1.5, 0, 0, replayed=True)
STEP = NarrativeStep(company="MOL", topic="aircraft", years=[2024, 2025])


def passage(page: int, relevant: bool) -> Passage:
    return Passage(
        id=f"p{page}", company="MOL", report="MOL annual report 2025", year=2025, kind="notes",
        section="", text="", page_pdf=page, page_printed=page, score=0.5, rerank_score=0.5,
        grade="answers" if relevant else "unrelated",
    )  # fmt: skip


class Fixed(Searcher):
    """Returns what it is given, without a search."""

    def __init__(self, passages: Sequence[Passage] | None) -> None:
        self.passages = passages

    def search(
        self, question: str, topic: str, company: str, years: Sequence[int]
    ) -> tuple[SearchResult, tuple[Call, ...]]:
        if self.passages is None:
            raise InvalidAnswer("no valid judgement after two attempts", (CALL, CALL))
        result = SearchResult(
            company=company, years=tuple(years), topic=topic, queries=[["aircraft"], ["planes"]],
            passages=list(self.passages),
        )  # fmt: skip
        return result, (CALL,)


@pytest.mark.req("TL-3", "GR-3")
def test_passages_are_kept_with_their_scores() -> None:
    found = [passage(12, True), passage(40, False)]
    result, calls = search_reports(Fixed(found), "Any aircraft?", STEP)
    assert result.search
    assert result.search.passages == found
    assert (result.errors, result.missing, calls) == ([], [], (CALL,))
    assert result.notes == ["On aircraft, see MOL annual report 2025, PDF page 12."]


@pytest.mark.req("TL-3", "RAG-4")
@pytest.mark.parametrize("passages", [[], [passage(12, False)]])
def test_no_evidence_is_said(passages: list[Passage]) -> None:
    result, _ = search_reports(Fixed(passages), "Any aircraft?", STEP)
    assert result.errors == [
        "I found nothing about this in the text of MOL's annual reports for 2024 and 2025:"
        " aircraft."
    ]


@pytest.mark.req("GR-7")
def test_search_without_a_valid_judgement_does_not_stop_the_answer() -> None:
    result, calls = search_reports(Fixed(None), "Any aircraft?", STEP)
    assert result.errors == [
        "The search in the text of MOL's annual reports for 2024 and 2025 did not work: aircraft."
    ]
    assert len(calls) == 2, "its time is counted"


def test_page_says_what_was_searched_and_kept() -> None:
    result, _ = search_reports(Fixed([passage(12, True), passage(40, False)]), "", STEP)
    line = describe("research", {"results": {"s1": result}})
    assert line == 'searched "aircraft", then "planes"; kept 1 of 2 passages: PDF page 12'


@pytest.mark.req("GR-1", "GR-3", "TL-3")
def test_question_about_the_text_reaches_the_search_module(analyst: Analyst) -> None:
    *_, (_, state) = analyst.stream("What does MOL say about its dependence on Russian crude? 2025")
    (result,) = state["results"].values()
    assert result.search
    assert result.search.found
    assert all(p.rerank_score is not None and p.page_pdf for p in result.search.passages)
    assert any("crude" in p.text.lower() for p in result.search.found)
    (timing,) = [timing for timing in state["timings"] if timing.node == "research"]
    assert timing.model_seconds > 0


@pytest.fixture
def analyst(model: LLM) -> Analyst:
    return Analyst(model, Store(Path(__file__).parents[2] / "data" / "analyst.duckdb"))
