"""The search module as a step of the main graph."""

from collections.abc import Sequence
from pathlib import Path

import pytest

from analyst.config import Settings
from analyst.graph.build import Analyst
from analyst.llm import LLM, Call, NotRecorded
from analyst.plans import NarrativeStep
from analyst.rag.graph import Searcher
from analyst.rag.rerank import Reranker
from analyst.store import Store
from analyst.tools import search_reports
from analyst.types import Passage, SearchResult
from analyst.ui.describe import describe

DATABASE = Path(__file__).parents[2] / "data" / "analyst.duckdb"
CALL = Call("", "", 0, 0, 1.5, 0, 0, replayed=True)
STEP = NarrativeStep(company="MOL", topic="aircraft", years=[2024, 2025])


def passage(page: int, relevant: bool, year: int = 2025) -> Passage:
    return Passage(
        id=f"p{page}", company="MOL", report=f"MOL annual report {year}", year=year, kind="notes",
        section="", text="", page_pdf=page, page_printed=page, score=0.5, rerank_score=0.5,
        grade="answers" if relevant else "unrelated",
    )  # fmt: skip


class Fixed(Searcher):
    """Returns what it is given, without a search."""

    def __init__(self, passages: Sequence[Passage], failed: bool = False) -> None:
        self.passages, self.failed = passages, failed

    def search(
        self, question: str, topic: str, company: str, years: Sequence[int]
    ) -> tuple[SearchResult, tuple[Call, ...]]:
        result = SearchResult(
            company=company, years=tuple(years), topic=topic, queries=[["aircraft"], ["planes"]],
            passages=list(self.passages), failed=self.failed,
        )  # fmt: skip
        return result, (CALL,)


@pytest.mark.req("TL-3", "GR-3")
def test_passages_are_kept_with_their_scores() -> None:
    found = [passage(12, True), passage(40, False)]
    result, calls = search_reports(Fixed(found), "Any aircraft?", STEP)
    assert result.search
    assert result.search.passages == found
    assert (result.missing, calls) == ([], (CALL,))


@pytest.mark.req("TL-3", "GR-6")
def test_year_without_a_passage_is_named() -> None:
    result, _ = search_reports(Fixed([passage(12, True)]), "Any aircraft?", STEP)
    assert result.notes == ["On aircraft, see MOL annual report 2025, PDF page 12."]
    assert result.errors == [
        "I found nothing about this in the text of MOL's annual report for 2024: aircraft."
    ]


@pytest.mark.req("TL-3", "GR-6")
def test_several_topics_are_not_all_claimed_for_one_page() -> None:
    """It is not known which of them a passage answers."""
    step = STEP.model_copy(update={"topic": "shareholders; auditors", "years": [2025]})
    result, _ = search_reports(Fixed([passage(12, True)]), "Shareholders and auditors?", step)
    assert result.notes == [
        "At least a part of this is in MOL annual report 2025, PDF page 12: shareholders; auditors."
    ]


@pytest.mark.req("TL-3", "RAG-4")
@pytest.mark.parametrize("passages", [[], [passage(12, False)]])
def test_no_evidence_is_said(passages: list[Passage]) -> None:
    result, _ = search_reports(Fixed(passages), "Any aircraft?", STEP)
    assert result.errors == [
        "I found nothing about this in the text of MOL's annual reports for 2024 and 2025:"
        " aircraft."
    ]


@pytest.mark.req("GR-7")
def test_search_without_a_valid_judgement_is_not_called_empty() -> None:
    failed = Fixed([passage(12, False)], failed=True)
    result, _ = search_reports(failed, "Any aircraft?", STEP)
    assert result.errors == [
        "The search in the text of MOL's annual reports for 2024 and 2025 did not work: aircraft."
    ]
    assert result.search, "what was looked at stays in the state"


@pytest.mark.req("GR-7")
def test_figures_are_given_although_the_search_cannot_run(model: LLM, tmp_path: Path) -> None:
    """Without a reranker, the whole answer was lost, with figures that had been found."""
    question = "Which lines made MOL's operating profit fall in 2025?"
    no_reranker = Reranker(Settings(reranker=tmp_path))
    store = Store(DATABASE)
    state = Analyst(model, store, Searcher(model, no_reranker, store)).answer(question)
    assert "HUF 148,384 million" in state["answer"].text
    assert "The search in the text of MOL's annual report for 2025 did not work" in (
        state["answer"].text
    )
    assert "make reranker" in state["answer"].text


def test_missing_recording_is_not_hidden(tmp_path: Path) -> None:
    class Unrecorded(Fixed):
        def search(
            self, question: str, topic: str, company: str, years: Sequence[int]
        ) -> tuple[SearchResult, tuple[Call, ...]]:
            raise NotRecorded("never recorded")

    with pytest.raises(NotRecorded):
        search_reports(Unrecorded([]), "", STEP)


def test_page_says_what_was_searched_and_kept() -> None:
    found = [passage(93, True), passage(12, False), passage(93, True, 2024), passage(40, True)]
    result, _ = search_reports(Fixed(found), "", STEP)
    line = describe("research", {"results": {"s1": result}})
    assert line == (
        'searched "aircraft", then "planes"; kept 3 of 4 passages:'
        " 2024, PDF page 93; 2025, PDF page 40, 93"
    )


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
    return Analyst(model, Store(DATABASE))
