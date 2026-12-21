"""The search module as a step of the main graph."""

from collections.abc import Sequence
from pathlib import Path

import pytest

from analyst.config import Settings
from analyst.graph.build import Analyst
from analyst.graph.nodes import Nodes
from analyst.graph.state import State
from analyst.llm import LLM, Call
from analyst.plans import FactStep, NarrativeStep, Plan, Step, Task, tasks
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
    """Returns what it is given, without a search. Keeps the questions."""

    def __init__(self, passages: Sequence[Passage], failed: str = "") -> None:
        self.passages, self.failed = passages, failed
        self.questions: list[str] = []

    def search(
        self, question: str, topic: str, company: str, years: Sequence[int]
    ) -> tuple[SearchResult, tuple[Call, ...]]:
        self.questions.append(question)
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
def test_pages_are_named_and_a_year_without_any() -> None:
    """Which of several topics a page answers is not known, so none is promised."""
    step = STEP.model_copy(update={"topic": "shareholders; auditors"})
    result, _ = search_reports(Fixed([passage(12, True)]), "Shareholders and auditors?", step)
    assert result.notes == [
        "Passages that may help, searched for shareholders; auditors:"
        " MOL annual report 2025, PDF page 12."
    ]
    assert result.errors == [
        "I found nothing about this in the text of MOL's annual report for 2024:"
        " shareholders; auditors."
    ]


@pytest.mark.req("TL-3")
@pytest.mark.parametrize("with_figure", [True, False])
def test_question_that_also_asks_for_a_figure_is_not_searched_for(with_figure: bool) -> None:
    """A page about the figure was taken as the answer to the rest, and the rest was not found."""
    figure = FactStep(company="MOL", item="income_tax", years=[2025])
    steps: list[Step] = [figure, STEP] if with_figure else [STEP]
    searcher = Fixed([])
    state: State = {
        "question": "MOL's income tax in 2025, and its aircraft?",
        "plan": Plan(steps=steps),
        "tasks": tasks([STEP]),
    }
    Nodes(LLM(Settings()), Store(DATABASE), searcher).research(state)
    assert searcher.questions == ["" if with_figure else state["question"]]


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
    failed = Fixed([passage(12, False)], failed="No answer.")
    result, _ = search_reports(failed, "Any aircraft?", STEP)
    assert result.errors == [
        "The search in the text of MOL's annual reports for 2024 and 2025 did not work: aircraft."
        " No answer."
    ]
    assert result.search, "what was looked at stays in the state"


@pytest.mark.req("GR-7")
def test_figures_are_given_although_the_search_cannot_run(model: LLM, tmp_path: Path) -> None:
    """Without a reranker, the whole answer was lost, with figures that had been found."""
    question = "How did MVM's revenue change in 2025, and what does management give as the reason?"
    no_reranker = Reranker(Settings(reranker=tmp_path))
    store = Store(DATABASE)
    state = Analyst(model, store, Searcher(model, no_reranker, store)).answer(question)
    assert "HUF 719,682 million" in state["answer"].text
    assert "The search in the text of MVM's annual report for 2025 did not work" in (
        state["answer"].text
    )
    assert "make reranker" in state["answer"].text


def test_page_says_what_was_searched_and_kept() -> None:
    found = [passage(93, True), passage(12, False), passage(93, True, 2024), passage(40, True)]
    result, _ = search_reports(Fixed(found), "", STEP)
    state: State = {"results": {"s1": result}, "tasks": [Task(id="s1", step=STEP)]}
    assert describe("research", state) == (
        'MOL, search for "aircraft", 2024, 2025 → '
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
