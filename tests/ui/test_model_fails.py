"""The model stops in the middle of an answer. The page says so, and what is shown instead."""

import logging
from typing import Any

import pytest
from streamlit.testing.v1 import AppTest

from analyst.graph.state import State
from analyst.llm import LLM, Unavailable
from analyst.types import Answer, Passage, Reading, SearchResult, StepResult, Writing
from analyst.ui.describe import after_failure
from tests.ui.test_answers import ASSETS, REASON, ask, words
from tests.ui.test_app import open_page

CRUDE = "What does MOL say about its dependence on Russian crude? 2025"
WHY = "the model runner has stopped"


@pytest.fixture
def page(monkeypatch: pytest.MonkeyPatch) -> AppTest:
    return open_page(monkeypatch, "replay")


def fail(monkeypatch: pytest.MonkeyPatch, schema_name: str, after: int = 0) -> None:
    """Let the model fail whenever it is asked for this, but not the first times."""
    complete, asked = LLM.complete, [0]

    def fails(self: LLM, prompt: Any, schema: Any = None) -> Any:
        if schema.__name__ == schema_name:
            asked[0] += 1
            if asked[0] > after:
                raise Unavailable(WHY)
        return complete(self, prompt, schema)

    monkeypatch.setattr(LLM, "complete", fails)


@pytest.mark.req("UI-1", "UI-2")
def test_answer_without_its_text_is_a_warning(
    page: AppTest, monkeypatch: pytest.MonkeyPatch
) -> None:
    fail(monkeypatch, "Reading")
    ask(page, CRUDE)
    (warning,) = page.warning
    assert "The model failed while it wrote the answer" in warning.value
    assert "only the pages that may help" in warning.value
    assert "figures" not in warning.value, "nobody asked for one"
    ask(page, ASSETS)
    assert len(page.warning) == 1, "it stays with its own answer"


@pytest.mark.req("UI-1", "UI-2")
def test_warning_says_that_the_figures_are_not_affected(
    page: AppTest, monkeypatch: pytest.MonkeyPatch
) -> None:
    fail(monkeypatch, "Reading")
    ask(page, REASON)
    assert "The figures are not affected" in page.warning[0].value
    assert "HUF 719,682 million" in words(page)


@pytest.mark.req("UI-1", "UI-2")
def test_figures_without_a_sentence_about_them_are_only_a_note(
    page: AppTest, monkeypatch: pytest.MonkeyPatch
) -> None:
    fail(monkeypatch, "Choice")
    ask(page, ASSETS)
    assert not page.warning
    assert "The figures are not affected" in page.info[-1].value


@pytest.mark.req("UI-1", "UI-2")
def test_failure_in_the_second_draft_is_only_a_note(
    page: AppTest, monkeypatch: pytest.MonkeyPatch
) -> None:
    fail(monkeypatch, "Reading", after=1)
    ask(page, REASON)
    assert not page.warning
    assert "The model failed while it corrected the answer" in page.info[-1].value
    last = [text.value for text in page.markdown if text.value.startswith("**verify**")][-1]
    assert "The model failed" not in last, "the step keeps what it found"


@pytest.mark.req("UI-2")
@pytest.mark.parametrize("schema_name", ["Draft", "Reading"])
def test_failure_of_the_model_is_logged_once_without_the_question(
    page: AppTest,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    schema_name: str,
) -> None:
    fail(monkeypatch, schema_name)
    with caplog.at_level(logging.WARNING):
        ask(page, CRUDE)
    lines = [record.getMessage() for record in caplog.records if WHY in record.getMessage()]
    assert len(lines) == 1
    assert "crude" not in caplog.text


@pytest.mark.req("UI-1")
def test_whole_answer_has_no_warning(page: AppTest) -> None:
    ask(page, REASON)
    assert not page.warning
    assert len(page.info) == 1, "replay mode"


@pytest.mark.req("UI-2")
def test_failure_that_the_second_draft_made_good_is_no_note() -> None:
    """With two searches: one fails, the other needs a correction, and then both are read."""
    search = SearchResult(company="MOL", years=(2025,), topic="a", queries=[], passages=[])
    draft = Writing(readings={"s1": Reading(stated="no", not_stated="", findings=[])})
    state: State = {
        "results": {"s1": StepResult(search=search)},
        "draft": draft,
        "answer": Answer(text="x"),
    }
    assert after_failure(state) == ("", False)


@pytest.mark.req("UI-1")
def test_warning_about_one_of_two_searches_speaks_of_a_part() -> None:
    passage = Passage(
        **{"id": "a", "company": "MOL", "report": "MOL annual report 2025", "year": 2025},
        **{"kind": "notes", "section": "", "text": "a", "page_pdf": 1, "page_printed": 1},
        **{"score": 0.5, "grade": "answers"},
    )
    search = SearchResult(company="MOL", years=(2025,), topic="a", queries=[], passages=[passage])
    state: State = {
        "results": {"s1": StepResult(search=search), "s2": StepResult(search=search)},
        "draft": Writing(readings={"s1": Reading(stated="no", not_stated="", findings=[])}),
        "answer": Answer(text="x"),
    }
    text, is_missing = after_failure(state)
    assert is_missing
    assert "For a part of the question you see only the pages that may help" in text
    state["draft"] = Writing()
    assert "Instead of what the reports say about this" in after_failure(state)[0]
