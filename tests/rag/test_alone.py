"""Two real questions through the search module, with recorded answers of the models."""

from pathlib import Path

import pytest

from analyst.llm import LLM
from analyst.rag.__main__ import show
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
