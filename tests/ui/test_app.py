"""The page opens at once and says what the models are doing."""

from pathlib import Path

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from analyst.cite import cell
from analyst.llm import LLM, ModelState, Unavailable
from analyst.rag.rerank import Reranker
from analyst.ui.start import EXAMPLES, RECORDED

APP = Path(__file__).parents[2] / "src" / "analyst" / "ui" / "app.py"


def open_page(monkeypatch: pytest.MonkeyPatch, mode: str, *shares: float | str | None) -> AppTest:
    """Open the page. Each share describes a model; "missing" is one that is not installed."""
    monkeypatch.setenv("LLM_MODE", mode)
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://127.0.0.1:9")  # no server there
    if shares:
        states = tuple(
            ModelState(f"model-{i}", share != "missing", None if isinstance(share, str) else share)
            for i, share in enumerate(shares)
        )
        monkeypatch.setattr(LLM, "states", lambda self: states)
    st.cache_resource.clear()
    page = AppTest.from_file(str(APP)).run(timeout=20)
    assert not page.exception
    return page


def test_models_on_the_gpu(monkeypatch: pytest.MonkeyPatch) -> None:
    assert "on the GPU" in open_page(monkeypatch, "live", 1.0, 1.0).success[0].value


def test_model_partly_on_the_cpu_is_a_warning(monkeypatch: pytest.MonkeyPatch) -> None:
    warnings = [box.value for box in open_page(monkeypatch, "live", 0.6, 1.0).warning]
    assert any("model-0: not completely on a GPU" in text for text in warnings)


def test_missing_model_is_named(monkeypatch: pytest.MonkeyPatch) -> None:
    assert "Waiting for model-1." in open_page(monkeypatch, "live", None, "missing").info[0].value


@pytest.mark.req("UI-8", "PK-6")
def test_nothing_can_be_asked_until_the_models_are_there(monkeypatch: pytest.MonkeyPatch) -> None:
    """A question in the minutes of the first download could only end in an error."""
    page = open_page(monkeypatch, "live", 1.0, "missing")
    assert [button.disabled for button in page.button] == [True] * len(EXAMPLES)
    assert page.chat_input[0].disabled
    ready = (ModelState("model-0", True, 1.0), ModelState("model-1", True, 1.0))
    monkeypatch.setattr(LLM, "states", lambda self: ready)
    page.run(timeout=20)
    assert not any(button.disabled for button in page.button)
    assert not page.chat_input[0].disabled


def test_question_typed_just_before_the_models_are_there_is_not_lost(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The page was open before the server knew that a model is missing, so it was not locked."""
    page = open_page(monkeypatch, "live")  # no server
    missing = (ModelState("model-0", True, 1.0), ModelState("model-1", False, None))
    ready = (ModelState("model-0", True, 1.0), ModelState("model-1", True, 1.0))
    page.session_state["is_waiting"] = True  # as the part of the page that looks again leaves it
    assert not page.chat_input[0].disabled
    monkeypatch.setattr(LLM, "states", lambda self: ready)
    page.chat_input[0].set_value(EXAMPLES[0][1]).run(timeout=20)
    assert page.chat_message[0].markdown[0].value == EXAMPLES[0][1]
    monkeypatch.setattr(LLM, "states", lambda self: missing)
    page.run(timeout=20)
    assert page.chat_input[0].disabled


def test_missing_server_does_not_lock_the_page(monkeypatch: pytest.MonkeyPatch) -> None:
    """It can come back at any time, and an error of the server stands beside its question."""
    assert not open_page(monkeypatch, "live").chat_input[0].disabled


def test_models_are_loaded_when_the_page_opens(monkeypatch: pytest.MonkeyPatch) -> None:
    loaded = []
    monkeypatch.setattr(LLM, "load", lambda self: loaded.append(True))
    open_page(monkeypatch, "live", None, None)
    assert loaded


def test_missing_reranker_is_named_before_the_first_question(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("RERANKER_PATH", str(tmp_path))
    warnings = [box.value for box in open_page(monkeypatch, "live", 1.0, 1.0).warning]
    assert any("make reranker" in text for text in warnings)


def test_warning_goes_once_the_reranker_is_there(monkeypatch: pytest.MonkeyPatch) -> None:
    def missing(self: Reranker) -> None:
        raise Unavailable("make reranker")

    monkeypatch.setattr(Reranker, "load", missing)
    page = open_page(monkeypatch, "live", 1.0, 1.0)
    assert page.warning
    monkeypatch.setattr(Reranker, "load", lambda self: None)
    assert not page.run(timeout=20).warning


def test_missing_server_is_an_error_on_the_page(monkeypatch: pytest.MonkeyPatch) -> None:
    assert "cannot be used" in open_page(monkeypatch, "live").error[0].value


@pytest.mark.req("PK-7")
def test_replay_mode_is_named_and_needs_no_server(monkeypatch: pytest.MonkeyPatch) -> None:
    page = open_page(monkeypatch, "replay")
    assert "answers are recorded" in page.info[0].value
    assert not page.error


@pytest.mark.req("UI-1")
def test_question_is_answered_with_figure_page_and_steps(monkeypatch: pytest.MonkeyPatch) -> None:
    page = open_page(monkeypatch, "replay")
    page.chat_input[0].set_value("What were MOL's total assets in 2025?").run(timeout=20)
    assert not page.exception
    text = "\n".join(element.value for element in page.markdown)
    assert "HUF 8,193,438 million (Total assets 2025, MOL annual report 2025, PDF page 199)" in text
    assert "**Status:** validated" in text
    assert all(f"**{node}**" in text for node in ("plan", "facts", "synthesise", "verify"))


@pytest.mark.req("UI-1", "TL-5")
def test_change_is_shown_with_every_line_behind_it(monkeypatch: pytest.MonkeyPatch) -> None:
    page = open_page(monkeypatch, "replay")
    question = "Which lines made MOL's operating profit fall in 2025?"
    page.chat_input[0].set_value(question).run(timeout=20)
    assert not page.exception
    text = "\n".join(element.value for element in page.markdown)
    assert "| Line | 2024 | 2025 | Effect |" in text
    assert "| Employee benefits expense | 444,386 | 499,012 | HUF -54,626 million |" in text


@pytest.mark.req("UI-9")
def test_sentence_from_the_text_shows_its_quote(monkeypatch: pytest.MonkeyPatch) -> None:
    page = open_page(monkeypatch, "replay")
    question = "What does MOL say about its dependence on Russian crude? 2025"
    page.chat_input[0].set_value(question).run(timeout=20)
    quotes = [box for box in page.expander if box.label.startswith("Quote from MOL annual report")]
    assert quotes
    assert all(box.markdown[0].value.startswith("> ") for box in quotes)
    assert all("no sum checks its numbers" in box.markdown[1].value for box in quotes)


def test_label_cannot_break_the_table() -> None:
    assert cell("Gas | power sales") == "Gas \\| power sales"


def test_input_that_is_no_question_gets_a_note_and_no_figure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    page = open_page(monkeypatch, "replay")
    page.chat_input[0].set_value("test").run(timeout=20)
    assert not page.exception
    text = "\n".join(element.value for element in page.markdown)
    assert "That is not a question I can look up." in text
    assert "refused: no question" in text
    assert "HUF" not in text


@pytest.mark.req("PK-7")
def test_question_without_a_recording_is_refused_clearly(monkeypatch: pytest.MonkeyPatch) -> None:
    page = open_page(monkeypatch, "replay")
    page.chat_input[0].set_value("Something never recorded?").run(timeout=20)
    assert not page.exception
    (error,) = [box.value for box in page.error]
    assert error.startswith("This question has no recorded answer.")
    assert "the recorded questions" in error
    assert ".json" not in error and "LLM_MODE" not in error, "no file names for a visitor"


@pytest.mark.req("PK-7")
def test_recorded_questions_are_offered_on_the_first_page(monkeypatch: pytest.MonkeyPatch) -> None:
    page = open_page(monkeypatch, "replay")
    offered = [button.label for button in page.button]
    assert offered == list(RECORDED)


@pytest.mark.req("PK-7")
def test_recorded_questions_stay_within_reach_after_an_answer(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    page = open_page(monkeypatch, "replay")
    page.button[0].click().run(timeout=20)
    assert page.expander[-1].label == "All recorded questions"
    assert [button.label for button in page.expander[-1].button] == list(RECORDED)
    page.expander[-1].button[1].click().run(timeout=20)
    assert not page.exception
    assert [box.markdown[0].value for box in page.chat_message[::2]] == list(RECORDED[:2])
    assert len(page.button) == len(RECORDED), "the list stands there once"


@pytest.mark.req("PK-7")
def test_recorded_answer_is_called_recorded(monkeypatch: pytest.MonkeyPatch) -> None:
    page = open_page(monkeypatch, "replay")
    page.chat_input[0].set_value(EXAMPLES[0][1]).run(timeout=20)
    assert page.status[0].label.startswith("Recorded answer")
