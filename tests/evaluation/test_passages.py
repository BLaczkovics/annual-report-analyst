"""The labelled searches fit the database, and the comparison counts as its columns say."""

from pathlib import Path

import duckdb
import pytest

from analyst.rag.graph import KEPT
from analyst.types import Grade, Passage, SearchResult
from evaluation.passages import Score, Search, searches
from evaluation.questions import load

DATABASE = Path(__file__).parents[2] / "data" / "analyst.duckdb"
ALL = [*searches(), *searches("unseen")]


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
    assert [search.number for search in ALL] == list(range(1, len(ALL) + 1))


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


def result(*passages: Passage, passes: int = 1, failed: str = "") -> SearchResult:
    return SearchResult(
        company="MOL", years=(2025,), topic="", queries=[["q"]] * passes,
        passages=list(passages), failed=failed,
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
    score.add(
        result(passage("a", None), failed="no answer"), labelled()
    )  # not judged is not "nothing"
    score.add(
        result(passage("a", None), failed="no answer"), labelled("a")
    )  # and shown all the same
    assert score == Score(
        answerable=3, answered=2, empty=3, said_so=1, kept=4, right=2, shown=3, shown_kept=1,
        second=2, failed=2,
    )  # fmt: skip
