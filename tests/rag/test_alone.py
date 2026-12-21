"""Two real questions through the search module, with recorded answers of the models."""

from pathlib import Path

import pytest

from analyst.llm import LLM
from analyst.rag.__main__ import main, show
from analyst.rag.graph import KEPT, Searcher
from analyst.rag.rerank import Reranker
from analyst.store import Store
from analyst.types import Grade, Passage, SearchResult

STORE = Store(Path(__file__).parents[2] / "data" / "analyst.duckdb")


def ask(model: LLM, question: str, company: str) -> SearchResult:
    result, _ = Searcher(model, Reranker(model.settings), STORE).search(
        question, "", company, [2025]
    )
    return result


@pytest.mark.req("RAG-1", "RAG-2", "RAG-4", "RAG-5")
def test_words_of_a_report_find_the_note(model: LLM) -> None:
    result = ask(model, "Is someone taking MVM to court?", "MVM")
    (queries,) = result.queries
    assert len(queries) == 4, "the question as it is, and three queries of the model"
    assert [p.section for p in result.found] == ["34. Off-balance sheet liabilities"]
    assert "Result: 1 passage that answers." in "\n".join(show(result))


@pytest.mark.req("RAG-1", "RAG-4")
def test_what_the_reports_do_not_have_is_no_evidence(model: LLM) -> None:
    result = ask(model, "Does MOL hold any cryptocurrencies?", "MOL")
    first, second = result.queries
    assert not set(first) & set(second)
    lines = list(show(result))
    assert lines[-1] == "Result: no evidence."
    assert sum(line.startswith("Pass ") for line in lines) == 2


@pytest.mark.parametrize("wanted", [["mol", "2025"], ["MOL", "2023"], ["MOL", "then"]])
def test_report_that_is_not_there_is_not_called_empty(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], wanted: list[str]
) -> None:
    monkeypatch.setattr("sys.argv", ["analyst.rag", "Any aircraft?", *wanted])
    assert main() == 2
    assert "MOL 2024, MOL 2025, MVM 2024, MVM 2025" in capsys.readouterr().out


def test_every_pass_is_shown_with_its_own_passages() -> None:
    def passage(page: int, grade: Grade | None) -> Passage:
        return Passage(
            id=f"p{page}", company="MOL", report="MOL 2025", year=2025, kind="notes",
            section="Note | 1", text="", page_pdf=page, page_printed=page, score=0.5,
            rerank_score=0.25, grade=grade,
        )  # fmt: skip

    result = SearchResult(
        company="MOL", years=(2025,), topic="", queries=[["a"], ["b", "c"]], failed="No server.",
        passages=[*(passage(page, "unrelated") for page in range(KEPT)), passage(99, None)],
    )  # fmt: skip
    lines = list(show(result))
    second = lines.index("Pass 2, searched for:")
    rows = [line for line in lines if "| MOL 2025 |" in line]
    assert len(rows) == KEPT + 1
    assert rows[0] == "| 1 | MOL 2025 | 0 | Note \\| 1 | 0.50 | 0.25 | unrelated |"
    assert rows[-1] == "| 1 | MOL 2025 | 99 | Note \\| 1 | 0.50 | 0.25 | not judged |"
    assert lines.index(rows[-2]) < second < lines.index(rows[-1])
    assert lines[second + 1 : second + 3] == ["  b", "  c"]
    assert lines[-1] == "Result: stopped. No server."


def test_question_without_a_word_to_search_for_is_not_called_empty() -> None:
    nothing = SearchResult(company="MOL", years=(2025,), topic="", queries=[], passages=[])
    assert list(show(nothing)) == ["Result: the question has no word to search for."]
