"""The comparison of plans, and the plans of the questions the planner was built with."""

from pathlib import Path

import pytest

from analyst.graph.build import Analyst
from analyst.graph.state import State, Timing
from analyst.llm import LLM
from analyst.plans import Plan, RatioStep
from analyst.store import Store
from evaluation.plans import Case, building, contains, evaluation, judge, read, report, run, write

DATABASE = Path(__file__).parents[2] / "data" / "analyst.duckdb"
DEBT = RatioStep(company="MOL", name="net_debt", years=[2025])


def state(*steps: str, **more: object) -> State:
    plan = Plan(steps=[read(step) for step in steps])
    return {"plan": plan, "timings": [Timing("plan", 1, 1)], **more}  # type: ignore[typeddict-item]


def case(*plans: list[str], **more: object) -> Case:
    return Case.model_validate({"question": "?", "plans": plans, **more})


def test_steps_are_read_and_written_the_same_way() -> None:
    steps = ["change MVM revenue 2024 2025", "fact MOL cash 2025", "narrative MVM 2025"]
    assert write(read(step) for step in reversed(steps)) == steps
    assert read("ratio MOL net_debt 2025") == DEBT


def test_double_work_and_the_wording_of_a_search_do_not_count() -> None:
    planned = ["fact MOL cash 2025", "ratio MOL net_debt 2025"]
    assert write(read(step) for step in planned) == ["ratio MOL net_debt 2025"]
    searches = [read("narrative MOL 2024"), read("narrative MOL 2025")]
    assert write(searches) == ["narrative MOL 2024 2025"]


def test_more_than_needed_contains_what_is_needed() -> None:
    assert contains(["fact MOL cash 2024 2025", "narrative MOL 2025"], ["fact MOL cash 2025"])
    assert not contains(["fact MOL cash 2024"], ["fact MOL cash 2025"])
    assert contains([], [])
    assert not contains(["fact MOL cash 2024"], [])


def test_any_expected_plan_is_right_and_extra_steps_are_not() -> None:
    expected = case(["fact MOL cash 2025"], ["narrative MOL 2025"])
    right = judge(expected, state("narrative MOL 2025"))
    extra = judge(expected, state("narrative MOL 2025", "fact MOL equity 2025"))
    wrong = judge(expected, state("fact MOL equity 2025"))
    assert [(o.right, o.complete) for o in (right, extra, wrong)] == [
        (True, True),
        (False, True),
        (False, False),
    ]


def test_refusal_needs_the_right_reason_and_names() -> None:
    expected = case([], refused="not_covered", not_covered=["OMV"])
    answer = {"answer": None, "refusal": "not_covered", "not_covered": ["OMV"]}
    assert judge(expected, state(**answer)).right
    assert not judge(expected, state(**answer | {"refusal": "off_topic"})).right
    assert not judge(expected, state(**answer | {"not_covered": []})).right


def test_questions_for_building_are_not_those_of_the_evaluation() -> None:
    ours = {entry.number for entry in building() if entry.number}
    theirs = {entry.number for entry in evaluation()}
    assert (len(ours), len(theirs)) == (20, 20)
    assert not ours & theirs


@pytest.mark.req("GR-2")
def test_plans_of_the_building_questions(model: LLM) -> None:
    outcomes = run(Analyst(model, Store(DATABASE)), building())
    assert {o.case.question for o in outcomes if not o.complete} == {
        "Dividends paid by MOL during 2025 vs free cash flow",
        "If I had to lend five-year unsecured to one of them, MOL or MVM, which has the stronger"
        " standalone credit on the 2024 and 2025 numbers? Give me the case for each, not a"
        " lecture",
    }
    assert sum(o.right for o in outcomes) >= 41
    assert "- Nothing needed is missing: 44 of 46" in list(report(outcomes))
