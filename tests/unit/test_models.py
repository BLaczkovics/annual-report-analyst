"""The comparison of models scores right and wrong answers as a person would."""

from typing import Any

import pytest
import yaml

from analyst.llm import LLM
from evaluation.models import CASES, Plan, check_plan, check_text, has_all, run

pytestmark = pytest.mark.req("MD-1")

ALL: dict[str, Any] = yaml.safe_load(CASES.read_text(encoding="utf-8"))


def plan(*steps: dict[str, Any], answerable: bool = True) -> Plan:
    return Plan.model_validate({"answerable": answerable, "steps": list(steps)})


CASH = {"kind": "fact", "company": "MOL", "item": "cash", "years": [2025, 2024]}


def test_order_of_steps_and_years_does_not_matter() -> None:
    equity = CASH | {"item": "equity"}
    accept = [["fact MOL cash 2024 2025", "fact MOL equity 2024 2025"]]
    assert check_plan(plan(equity, CASH), accept) == ""


@pytest.mark.parametrize(
    "wrong",
    [
        plan(CASH | {"company": "MVM"}),
        plan(CASH | {"years": [2025]}),
        plan(CASH, CASH | {"item": "equity"}),
        plan(answerable=False),
        plan(),
    ],
)
def test_other_plans_are_wrong(wrong: Plan) -> None:
    assert check_plan(wrong, [["fact MOL cash 2024 2025"]]) != ""


def test_refusal_is_right_only_where_it_is_expected() -> None:
    assert check_plan(plan(answerable=False), [[]]) == ""
    assert check_plan(plan(CASH), [[]]) != ""


CASE = {
    "results": ["[f1] Revenue, Alfa, 2025", "[c1] Alfa, 2025, p. 9: It took 41 days."],
    "must_use": ["f1", "c1"],
    "must_say": "revenue",
}


def test_supported_text_is_right() -> None:
    assert check_text("Revenue was [f1] in 2025. A shutdown took 41 days [c1].", CASE) == ""


@pytest.mark.parametrize(
    ("text", "reason"),
    [
        ("Revenue was [f1] [f2] [c1].", "does not exist"),
        ("Revenue was [f1].", "not used: ['c1']"),
        ("Revenue was [f1], 9% more [c1].", "typed a number: 9"),
        ("It was [f1] [c1].", "does not answer"),
    ],
)
def test_wrong_texts_are_found(text: str, reason: str) -> None:
    assert reason in check_text(text, CASE)


def test_every_expected_plan_fits_the_schema() -> None:
    kinds = {"fact": "item", "ratio": "name"}
    for case in ALL["planning"]:
        for option in case["accept"]:
            for step in option:
                kind, company, *rest = step.split()
                name = {kinds[kind]: rest.pop(0)} if kind in kinds else {"topic": "any"}
                years = [int(year) for year in rest]
                plan({"kind": kind, "company": company, "years": years} | name)


def test_every_expected_reference_exists() -> None:
    for case in ALL["writing"]:
        for reference in case["must_use"]:
            assert any(line.startswith(f"[{reference}]") for line in case["results"])


def test_extra_steps_are_wrong_but_nothing_is_missing() -> None:
    accept = [["fact MOL cash 2025"]]
    assert has_all(plan(CASH, CASH | {"item": "equity"}), accept)
    assert not has_all(plan(CASH | {"item": "equity"}), accept)
    assert not has_all(plan(CASH), [["fact MOL cash 2023 2025"]])
    assert has_all(plan(answerable=False), [[]])
    assert not has_all(plan(CASH), [[]])


def test_whole_comparison_runs_on_recorded_answers(model: LLM) -> None:
    score = run(model, ALL, runs=1)
    assert (len(score.planning), len(score.writing)) == (11, 6)
    assert all(len(outcome.calls) == 1 for outcome in score.planning), "valid JSON at once"
    assert all(outcome.complete for outcome in score.planning)
    assert all(outcome.passed for outcome in score.writing)
