"""The comparison of plans, and the plans of the questions the planner was built with."""

from pathlib import Path

import pytest

from analyst.graph.build import Analyst
from analyst.graph.state import State, Timing
from analyst.llm import LLM
from analyst.plans import Plan, RatioStep, Refusal
from analyst.store import Store
from evaluation.plans import Case, building, contains, evaluation, judge, read, report, run, write

DATABASE = Path(__file__).parents[2] / "data" / "analyst.duckdb"
DEBT = RatioStep(company="MOL", name="net_debt", years=[2025])


def state(*steps: str, refusal: Refusal | None = None, missing: tuple[str, ...] = ()) -> State:
    plan = Plan(steps=[read(step) for step in steps], refusal=refusal, not_covered=list(missing))
    return {"plan": plan, "timings": [Timing("plan", 1, 1)]}


def case(*plans: list[str], **more: object) -> Case:
    return Case.model_validate({"question": "?", "plans": plans, **more})


def test_steps_are_read_and_written_the_same_way() -> None:
    steps = ["change MVM revenue 2024 2025", "fact MOL cash 2025", "narrative MVM 2025"]
    assert write(read(step) for step in reversed(steps)) == steps
    assert read("ratio MOL net_debt 2025") == DEBT


def test_double_work_and_the_wording_of_a_search_do_not_count() -> None:
    ratio = read("ratio MOL net_debt 2024 2025")
    change = ratio.model_copy(update={"change": True})
    assert write([ratio, change]) == ["ratio MOL net_debt 2024 2025"]
    searches = [read("narrative MOL 2024"), read("narrative MOL 2025")]
    assert write(searches) == ["narrative MOL 2024 2025"]


@pytest.mark.parametrize(
    ("planned", "expected", "enough"),
    [
        (["fact MOL cash 2024 2025", "narrative MOL 2025"], ["fact MOL cash 2025"], True),
        (["fact MOL cash 2024"], ["fact MOL cash 2025"], False),
        (["ratio MOL net_debt 2025"], ["fact MOL cash 2025"], True),  # it looks up the cash
        (["fact MOL cash 2025"], ["ratio MOL net_debt 2025"], False),
        (["narrative MOL 2024", "narrative MOL 2025"], ["narrative MOL 2024 2025"], True),
        ([], [], True),
        (["fact MOL cash 2024"], [], False),
    ],
)
def test_more_than_needed_contains_what_is_needed(
    planned: list[str], expected: list[str], enough: bool
) -> None:
    assert contains([read(s) for s in planned], [read(s) for s in expected]) == enough


def test_several_searches_count_as_one_and_are_shown() -> None:
    outcome = judge(case(["narrative MOL 2025"]), state("narrative MOL 2025", "narrative MOL 2025"))
    assert outcome.right
    table = "\n".join(report([outcome]))
    assert "counted as one: 1 of 1" in table
    assert "narrative MOL 2025<br>(and 1 more search)" in table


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


def test_refusal_needs_a_right_reason_and_names() -> None:
    expected = case([], refused=["not_covered"], not_covered=["OMV"])
    assert judge(expected, state(refusal="not_covered", missing=("OMV",))).right
    assert not judge(expected, state(refusal="off_topic", missing=("OMV",))).right
    unnamed = judge(expected, state(refusal="not_covered"))
    assert not unnamed.right
    assert "| refused: not_covered<br>not covered: OMV |" in list(report([unnamed]))[-1]


def test_no_plan_is_never_a_right_refusal() -> None:
    assert judge(case([]), state(refusal="off_topic")).right
    assert not judge(case([]), state(refusal="no_plan")).complete
    assert not judge(case([]), state(refusal="no_question")).complete


def test_questions_for_building_are_not_those_of_the_evaluation() -> None:
    ours = {entry.number for entry in building() if entry.number}
    theirs = {entry.number for entry in evaluation()}
    assert (len(ours), len(theirs)) == (20, 20)
    assert not ours & theirs


@pytest.mark.req("GR-2")
def test_plans_of_the_building_questions(model: LLM) -> None:
    outcomes = run(Analyst(model, Store(DATABASE)), building())
    assert {o.case.question for o in outcomes if not o.complete} == {
        "If I had to lend five-year unsecured to one of them, MOL or MVM, which has the stronger"
        " standalone credit on the 2024 and 2025 numbers? Give me the case for each, not a"
        " lecture",
    }
    assert sum(o.right for o in outcomes) >= 41
    assert "- Nothing needed is missing: 45 of 46" in list(report(outcomes))


@pytest.mark.req("GR-2")
def test_last_run_of_the_evaluation_questions_is_kept(model: LLM) -> None:
    """The first run missed 1, 3 and 14, see docs/evidence/T18/plans.md. The line that 14 asks for
    got a name later, and "both years" in 3 was fixed in T26 after its failure was known. So only
    the first run says how good the planner is."""
    outcomes = run(Analyst(model, Store(DATABASE)), evaluation())
    assert [o.case.number for o in outcomes if not o.complete] == [1]
    assert sum(o.right for o in outcomes) == 17
