"""The page opens at once and says what the models are doing."""

from pathlib import Path

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from analyst.llm import LLM, ModelState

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
    text = open_page(monkeypatch, "live", 0.6, 1.0).warning[0].value
    assert "model-0: not completely on a GPU" in text


def test_missing_model_is_named(monkeypatch: pytest.MonkeyPatch) -> None:
    assert "Waiting for model-1." in open_page(monkeypatch, "live", None, "missing").info[0].value


def test_models_are_loaded_when_the_page_opens(monkeypatch: pytest.MonkeyPatch) -> None:
    loaded = []
    monkeypatch.setattr(LLM, "load", lambda self: loaded.append(True))
    open_page(monkeypatch, "live", None, None)
    assert loaded


def test_missing_server_is_an_error_on_the_page(monkeypatch: pytest.MonkeyPatch) -> None:
    assert "cannot be used" in open_page(monkeypatch, "live").error[0].value


@pytest.mark.req("PK-7")
def test_replay_mode_is_named_and_needs_no_server(monkeypatch: pytest.MonkeyPatch) -> None:
    page = open_page(monkeypatch, "replay")
    assert "answers are recorded" in page.info[0].value
    assert not page.error
