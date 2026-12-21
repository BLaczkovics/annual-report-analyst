"""Whole questions with recorded answers of the model: what happens to a wrong sentence."""

import pytest

from analyst.config import Settings
from analyst.graph.build import Analyst
from analyst.llm import LLM
from analyst.store import Store


def replayed(question: str) -> tuple[list[str], str]:
    settings = Settings(mode="replay")
    steps, text = [], ""
    for node, state in Analyst(LLM(settings), Store(settings.database)).stream(question):
        steps.append(node)
        if state.get("answer"):
            text = state["answer"].text
    return steps, text


@pytest.mark.req("GR-5")
def test_miscopied_number_is_corrected_in_the_second_draft() -> None:
    # The first draft quoted a dividend of HUF 197,953 million. The report prints 197,959.
    steps, text = replayed("What is MOL's dividend policy according to the 2024 report?")
    assert steps.count("synthesise") == steps.count("verify") == 2
    assert "MOL approved a dividend of HUF 249.98 per share for 2023." in text
    assert "197,953" not in text
    assert "left out" not in text


@pytest.mark.req("GR-5")
def test_second_unsupported_number_is_removed_and_the_user_is_told() -> None:
    question = "MOL's biggest risks for lenders according to the 2025 report, not the boilerplate"
    steps, text = replayed(question)
    assert steps.count("synthesise") == steps.count("verify") == 2
    assert "10.0%" not in text  # a gearing ratio that the quote does not have
    assert '"The long-term healthy net gearing ratio is expected to be 30% debt' in text
    assert "In quotation marks: the words of the report." in text
    assert "Part of the answer was left out" in text


@pytest.mark.req("WW-3")
def test_question_about_a_change_and_its_reason_runs_every_step() -> None:
    question = "How did MVM's revenue change in 2025, and what does management give as the reason?"
    steps, text = replayed(question)
    assert set(steps) == {"plan", "facts", "calculate", "research", "synthesise", "verify"}
    assert "fell by HUF 719,682 million (15.9%)" in text
    assert "due to higher export capacity fee income" in text
    assert "MVM annual report 2025, PDF page 216" in text
