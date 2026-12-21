"""The labelled searches fit the database, and the comparison counts as its columns say."""

from collections.abc import Iterable
from pathlib import Path

import duckdb
import pytest

from analyst.config import Settings
from analyst.llm import LLM, Call
from analyst.rag.graph import KEPT
from analyst.rag.rerank import Reranker
from analyst.store import Store
from analyst.types import Grade, Passage, SearchResult
from evaluation import passages
from evaluation.passages import NoOrder, Score, Search, searches
from evaluation.questions import load

DATABASE = Path(__file__).parents[2] / "data" / "analyst.duckdb"
ALL = [
    search
    for name in ("chosen_on", "unseen", "everyday", "everyday_unseen")
    for search in searches(name)
]


def test_every_label_is_a_passage_of_the_reports_that_are_searched() -> None:
    """After a new ingestion the numbers of the passages can differ."""
    rows = duckdb.connect(str(DATABASE), read_only=True).execute(
        "SELECT c.id, r.company, r.fiscal_year FROM chunks c JOIN reports r ON r.id = c.report_id"
    )
    place = {name: (company, year) for name, company, year in rows.fetchall()}
    for search in ALL:
        for name in search.fitting + search.partly:
            company, year = place[name]
            assert company == search.company
            assert year in search.years


def test_no_passage_has_two_labels_and_no_number_comes_twice() -> None:
    for search in ALL:
        labels = search.fitting + search.partly
        assert len(labels) == len(set(labels)), search.number
    numbers = [search.number for search in ALL]
    assert len(numbers) == len(set(numbers))


@pytest.mark.req("MD-2")
def test_no_question_is_one_of_the_evaluation() -> None:
    evaluation = {question.question for question in load()}
    assert evaluation
    assert not evaluation & {search.question for search in ALL}


def passage(name: str, grade: Grade | None) -> Passage:
    return Passage(
        id=name, company="MOL", report="", year=2025, kind="notes", section="", text="",
        page_pdf=1, page_printed=1, score=0, grade=grade,
    )  # fmt: skip


def result(*shown: Passage, passes: int = 1, failed: str = "") -> SearchResult:
    return SearchResult(
        company="MOL", years=(2025,), topic="", queries=[["q"]] * passes,
        passages=list(shown), failed=failed,
    )  # fmt: skip


def labelled(*fitting: str) -> Search:
    return Search(
        number=1, question="", company="MOL", years=[2025], look_for="", fitting=list(fitting),
        partly=[],
    )  # fmt: skip


@pytest.mark.req("MD-2")
def test_score_worked_out_by_hand() -> None:
    score = Score()
    # Two kept, one of them right; one that answers is not kept, one was never shown.
    found = result(passage("a", "answers"), passage("b", "answers"), passage("c", "unrelated"))
    score.add(found, labelled("a", "c", "d"))
    # Found in the second pass only: counts as answered, but not for the first pass.
    first = [passage(f"x{number}", "same subject") for number in range(KEPT)]
    score.add(result(*first, passage("e", "answers"), passes=2), labelled("e"))
    score.add(result(passage("a", "same subject"), passes=2), labelled())  # rightly nothing
    score.add(result(passage("a", "answers")), labelled())  # wrongly something
    not_judged = result(passage("a", None), failed="no answer")
    score.add(not_judged, labelled())  # which is not the same as finding nothing
    score.add(not_judged, labelled("a"))  # and it was shown all the same
    assert score == Score(
        answerable=3, answered=2, empty=3, said_so=1, kept=4, right=2, shown=3, shown_kept=1,
        second=2, failed=2,
    )  # fmt: skip


# The tables. Two small sets, so that every cell can be counted by hand.

SMALL = {
    "chosen_on": [labelled("a", "b"), labelled()],
    "unseen": [labelled("c")],
    "everyday": [],
    "everyday_unseen": [],
}


class Scripted:
    """Stands in for the search module. What it does depends on the model or the reranker."""

    def __init__(self, llm: LLM, reranker: Reranker, store: Store) -> None:
        self.model = llm.settings.model
        self.order = "none" if isinstance(reranker, NoOrder) else reranker.settings.reranker.name

    def search(
        self, question: str, topic: str, company: str, years: list[int]
    ) -> tuple[SearchResult, tuple[Call, ...]]:
        grades: dict[str, list[Grade | None]] = {
            "keeps all": ["answers", "answers", "answers"],
            "keeps none": ["unrelated", "unrelated", "unrelated"],
            "fails": [None, None, None],
        }
        shown = [passage(n, g) for n, g in zip("abc", grades[self.model], strict=True)]
        passes = 2 if self.model == "keeps none" else 1
        call = Call("", "", 99, 0, {"keeps all": 1, "keeps none": 2}.get(self.model, 3), 0, 0, True)
        failed = "no answer" if self.model == "fails" else ""
        return result(*shown, passes=passes, failed=failed), (call,)

    def start(self, *about: object) -> dict[str, object]:
        return {}

    rewrite = retrieve = start

    def rerank(self, state: object) -> dict[str, list[Passage]]:
        orders = {"none": "xxxa", "first": "axcb", "late": "xbxx"}
        return {"chosen": [passage(name, None) for name in orders[self.order]]}


@pytest.fixture
def small(monkeypatch: pytest.MonkeyPatch) -> Settings:
    monkeypatch.setattr(passages, "searches", SMALL.__getitem__)
    monkeypatch.setattr(passages, "Searcher", Scripted)
    monkeypatch.setattr(Reranker, "load", lambda self: None)
    return Settings(mode="replay")


def cells(lines: Iterable[str]) -> list[list[str]]:
    rows = [line.strip("| ").split(" | ") for line in "\n".join(lines).splitlines()]
    return [row for row in rows if len(row) > 1 and row[0] not in ("Model", "Reranker")]


@pytest.mark.req("MD-2")
def test_table_of_the_models(small: Settings) -> None:
    lines = list(passages.compare_models(small, ["keeps all", "keeps none", "fails"]))
    assert cells(lines) == [
        ["keeps all", "1 of 1 (100%)", "0 of 1 (0%)", "2 of 6 (33%)", "2 of 2 (100%)",
         "0", "0", "1.0 s"],
        ["keeps none", "0 of 1 (0%)", "1 of 1 (100%)", "none", "0 of 2 (0%)", "2", "0", "2.0 s"],
        ["fails", "0 of 1 (0%)", "0 of 1 (0%)", "none", "0 of 2 (0%)", "0", "2", "3.0 s"],
        ["keeps all", "1 of 1 (100%)", "none", "1 of 3 (33%)", "1 of 1 (100%)", "0", "0", "1.0 s"],
        ["keeps none", "0 of 1 (0%)", "none", "none", "0 of 1 (0%)", "1", "0", "2.0 s"],
        ["fails", "0 of 1 (0%)", "none", "none", "0 of 1 (0%)", "0", "1", "3.0 s"],
    ]  # fmt: skip


def test_table_of_the_rerankers(small: Settings) -> None:
    lines = list(passages.compare_rerankers(small, ["models/first", "models/late"]))
    assert [row[:5] for row in cells(lines)] == [
        # kept at all, share of those kept, the first one, one of the first three
        ["none, order of the search", "1 of 1 (100%)", "1 of 4 (25%)", "0 of 1 (0%)",
         "0 of 1 (0%)"],
        ["first", "1 of 1 (100%)", "2 of 4 (50%)", "1 of 1 (100%)", "1 of 1 (100%)"],
        ["late", "1 of 1 (100%)", "1 of 4 (25%)", "0 of 1 (0%)", "1 of 1 (100%)"],
        ["none, order of the search", "0 of 1 (0%)", "0 of 4 (0%)", "0 of 1 (0%)", "0 of 1 (0%)"],
        ["first", "1 of 1 (100%)", "1 of 4 (25%)", "0 of 1 (0%)", "1 of 1 (100%)"],
        ["late", "0 of 1 (0%)", "0 of 4 (0%)", "0 of 1 (0%)", "0 of 1 (0%)"],
    ]  # fmt: skip


def test_without_a_reranker_the_order_stays() -> None:
    scores = NoOrder(Settings()).scores("", ["a", "b", "c"])
    assert scores == sorted(scores, reverse=True)
