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
    # The first draft gave 19,993 employees with a quote that does not have this number.
    steps, text = replayed("What does MVM say about its number of employees in 2025?")
    assert steps.count("synthesise") == steps.count("verify") == 2
    assert "19,993 employees" in text
    assert "left out" not in text


@pytest.mark.req("GR-5")
def test_second_unsupported_number_is_removed_and_the_user_is_told() -> None:
    question = "MOL's biggest risks for lenders according to the 2025 report, not the boilerplate"
    steps, text = replayed(question)
    assert steps.count("synthesise") == steps.count("verify") == 2
    assert "significant debt" not in text  # its quote is not in the passage
    assert "Part of the answer was left out" in text


@pytest.mark.req("GR-5")
def test_words_of_the_report_take_the_place_of_a_sentence_that_was_wrong_twice() -> None:
    steps, text = replayed("What is MOL's dividend policy according to the 2024 report?")
    assert steps.count("synthesise") == steps.count("verify") == 2
    assert '- "The approved dividend (HUF 197,959 million) and the dividend shown' in text
    assert "In quotation marks: the words of the report." in text


@pytest.mark.req("WW-3")
def test_question_about_a_change_and_its_reason_runs_every_step() -> None:
    question = "How did MVM's revenue change in 2025, and what does management give as the reason?"
    steps, text = replayed(question)
    assert set(steps) == {"plan", "facts", "calculate", "research", "synthesise", "verify"}
    assert "fell by HUF 719,682 million (15.9%)" in text
    assert "due to higher export capacity fee income" in text
    assert "MVM annual report 2025, PDF page 216" in text
