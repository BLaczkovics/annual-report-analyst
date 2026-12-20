"""Two real questions through the search module, with recorded answers of the models."""

from pathlib import Path

import pytest

from analyst.llm import LLM
from analyst.rag.__main__ import main, show
from analyst.rag.graph import Searcher
from analyst.rag.rerank import Reranker
from analyst.store import Store
from analyst.types import SearchResult

STORE = Store(Path(__file__).parents[2] / "data" / "analyst.duckdb")


def ask(model: LLM, question: str, company: str) -> SearchResult:
    result, _ = Searcher(model, Reranker(model.settings), STORE).search(
        question, "", company, [2025]
    )
    return result


@pytest.mark.req("RAG-1", "RAG-2", "RAG-4", "RAG-5")
def test_second_pass_with_other_words_finds_the_note(model: LLM) -> None:
    result = ask(model, "What if somebody sues MVM?", "MVM")
    first, second = result.queries
    assert not set(first) & set(second)
    assert [p.section for p in result.found] == ["34. Off-balance sheet liabilities"]
    assert "Result: 1 passage that answers." in "\n".join(show(result))


@pytest.mark.req("RAG-1", "RAG-4")
def test_what_the_reports_do_not_have_is_no_evidence(model: LLM) -> None:
    result = ask(model, "Does MOL hold any cryptocurrencies?", "MOL")
    assert len(result.queries) == 2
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
