"""How the real model plans, with recorded answers."""

from pathlib import Path

import pytest

from analyst.graph.build import Analyst
from analyst.llm import LLM
from analyst.store import Store

DATABASE = Path(__file__).parents[2] / "data" / "analyst.duckdb"


@pytest.fixture
def analyst(model: LLM) -> Analyst:
    return Analyst(model, Store(DATABASE))


@pytest.mark.parametrize("text", ["test", "MOL", "What can you do?"])
def test_input_that_is_no_question_gets_no_invented_plan(analyst: Analyst, text: str) -> None:
    assert analyst.answer(text)["answer"].refused


@pytest.mark.parametrize("text", ["cash MOL", "How much cash does MOL have?"])
def test_without_a_year_the_latest_one_is_taken(analyst: Analyst, text: str) -> None:
    (step,) = analyst.answer(text)["plan"].steps
    assert (step.company, step.item, step.years) == ("MOL", "cash", [2025])


def test_two_lines_are_not_replaced_by_their_total(analyst: Analyst) -> None:
    question = "What were MOL's current and non-current liabilities at the end of 2025?"
    items = [step.item for step in analyst.answer(question)["plan"].steps]
    assert sorted(items) == ["current_liabilities", "non_current_liabilities"]
