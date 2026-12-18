"""What code makes of a plan: allowed names, order of the steps, reasons to refuse."""

from pathlib import Path
from typing import get_args

import pytest
import yaml
from langgraph.graph import END
from pydantic import ValidationError

from analyst.graph.routing import NODE_FOR, next_node, open_task
from analyst.graph.state import State
from analyst.plans import (
    ChangeStep,
    Draft,
    FactStep,
    NarrativeStep,
    Plan,
    RatioStep,
    Step,
    WrittenChange,
    WrittenFigure,
    WrittenNarrative,
    WrittenOutside,
    inputs,
    named,
    not_covered,
    only_names,
    plan_for,
    refusal,
    settled,
    tasks,
    tidy,
)
from analyst.ratios import RATIOS, Ratio
from analyst.types import Answer, Item, StepResult

COMPANY_FILES = Path(__file__).parents[2] / "ingest" / "companies"
YEARS = [2023, 2024, 2025]

FIGURE = WrittenFigure(asks="cash", kind="figure", company="MOL", name="cash", years=[2025])
CASH = FactStep(company="MOL", item="cash", years=[2025])
MARGIN = RatioStep(company="MOL", name="operating_margin", years=[2025])
CHANGE = ChangeStep(company="MVM", item="revenue", years=[2024, 2025])
REASONS = NarrativeStep(company="MVM", topic="reasons", years=[2025])


def plan(*steps: Step, others: tuple[str, ...] = (), outside: tuple[str, ...] = ()) -> Plan:
    return Plan(other_companies=list(others), steps=list(steps), outside=list(outside))


def draft(*steps: WrittenFigure | WrittenNarrative | WrittenOutside, period: str = "2025") -> Draft:
    return Draft(period=period, other_companies=[], steps=list(steps))


# What the model may write


@pytest.mark.req("GR-2")
@pytest.mark.parametrize(
    "change",
    [
        {"company": "OMV"},
        {"name": "share_price"},
        {"years": [2019]},
        {"years": []},
        {"kind": "search"},
    ],
)
def test_schema_refuses_what_the_database_does_not_have(change: dict[str, object]) -> None:
    schema = plan_for(["MOL", "MVM"], YEARS, [2024, 2025])
    good = {
        "period": "2025",
        "other_companies": [],
        "steps": [FIGURE.model_dump()],
    }
    assert schema.model_validate(good).steps
    with pytest.raises(ValidationError):
        schema.model_validate(good | {"steps": [FIGURE.model_dump() | change]})


def test_model_cannot_leave_a_field_out() -> None:
    schema = plan_for(["MOL"], YEARS, [2025]).model_json_schema()
    objects = [schema, *schema["$defs"].values()]
    assert len(objects) == 5
    for entry in objects:
        assert set(entry["required"]) == set(entry["properties"])


def test_first_field_does_not_decide_the_kind_of_step() -> None:
    schema = plan_for(["MOL"], YEARS, [2025]).model_json_schema()
    assert {tuple(step["properties"])[:2] for step in schema["$defs"].values()} == {
        ("asks", "kind")
    }


def test_text_can_only_be_searched_in_years_that_have_a_report() -> None:
    schema = plan_for(["MVM"], YEARS, [2024, 2025])
    search = REASONS.model_dump() | {"asks": "reasons"}
    frame = {"period": "2025", "other_companies": []}
    assert schema.model_validate(frame | {"steps": [search]}).steps
    with pytest.raises(ValidationError):
        schema.model_validate(frame | {"steps": [search | {"years": [2023]}]})


def test_topic_outside_the_reports_is_no_step() -> None:
    written = Plan.of(draft(FIGURE, WrittenOutside(asks="share price", kind="outside")), "", 2025)
    assert (written.steps, written.outside) == ([CASH], ["share price"])


def test_figure_becomes_a_lookup_or_a_calculation() -> None:
    margin = FIGURE.model_copy(update={"name": "operating_margin"})
    search = WrittenNarrative(
        asks="why", kind="narrative", company="MVM", topic="reasons", years=[2025]
    )
    assert Plan.of(draft(FIGURE, margin, search), "in 2025", 2025).steps == [CASH, MARGIN, REASONS]


@pytest.mark.parametrize(
    ("question", "period", "years"),
    [
        ("cash MOL", "", [2025]),
        ("cash MOL", "none", [2025]),
        ("cash MOL", "last three years", [2025]),
        ("Cash of MOL since 2023", "since 2023", [2023, 2024, 2025]),
    ],
)
def test_several_years_only_if_the_question_names_a_period(
    question: str, period: str, years: list[int]
) -> None:
    every = FIGURE.model_copy(update={"years": [2023, 2024, 2025]})
    (step,) = Plan.of(draft(every, period=period), question, 2025).steps
    assert step.years == years


def test_change_of_a_ratio_is_the_ratio_in_both_years() -> None:
    values = {"asks": "", "kind": "change", "company": "MOL", "years": [2025]}
    line = WrittenChange.model_validate(values | {"name": "revenue"})
    ratio = WrittenChange.model_validate(values | {"name": "current_ratio"})
    assert settled(line, [2025]) == ChangeStep(company="MOL", item="revenue", years=[2024, 2025])
    assert settled(ratio, [2025]) == RatioStep(
        company="MOL", name="current_ratio", years=[2024, 2025]
    )


def test_no_name_is_both_a_line_and_a_ratio() -> None:
    assert not set(get_args(Item)) & set(RATIOS)


def test_lines_are_those_the_company_files_name() -> None:
    for path in COMPANY_FILES.glob("*.yaml"):
        items = yaml.safe_load(path.read_text(encoding="utf-8"))["items"].values()
        assert {name for statement in items for name in statement} == set(get_args(Item))


def test_every_ratio_is_defined() -> None:
    assert set(RATIOS) == set(get_args(Ratio))


# Tidy up


def test_steps_that_differ_only_in_the_years_are_joined() -> None:
    older = CASH.model_copy(update={"years": [2024, 2023]})
    assert tidy([CASH, older]) == [CASH.model_copy(update={"years": [2023, 2024, 2025]})]


def test_searches_for_different_topics_stay_apart() -> None:
    other = REASONS.model_copy(update={"topic": "risks"})
    assert tidy([REASONS, other]) == [REASONS, other]


def test_figures_a_calculation_looks_up_anyway_are_dropped() -> None:
    profit = FactStep(company="MOL", item="operating_profit", years=[2025])
    revenue = FactStep(company="MVM", item="revenue", years=[2025])
    assert tidy([profit, MARGIN, CASH]) == [MARGIN, CASH]
    assert tidy([revenue, CHANGE]) == [CHANGE]


def test_figure_for_a_year_the_calculation_does_not_need_stays() -> None:
    profit = FactStep(company="MOL", item="operating_profit", years=[2024, 2025])
    assert tidy([profit, MARGIN]) == [profit, MARGIN]


# Order


@pytest.mark.req("GR-7")
def test_inputs_come_before_the_calculation_and_are_named_by_it() -> None:
    found = tasks([REASONS, MARGIN])
    assert [task.step.kind for task in found] == ["fact", "fact", "ratio", "narrative"]
    assert [task.id for task in found] == ["s1", "s2", "s3", "s4"]
    assert found[2].needs == ("s1", "s2")
    assert found[3].needs == ()


@pytest.mark.req("GR-7")
def test_every_figure_is_looked_up_once() -> None:
    leverage = RatioStep(company="MOL", name="net_debt_to_ebitda", years=[2024, 2025])
    debt = RatioStep(company="MOL", name="net_debt", years=[2025])
    found = tasks([leverage, debt, CASH])
    looked_up = [
        figure for task in found if task.step.kind == "fact" for figure in inputs(task.step)
    ]
    assert len(looked_up) == len(set(looked_up)) == 10
    by_id = {task.id: task.step for task in found}
    for task in found:
        if isinstance(task.step, RatioStep):
            given = {figure for need in task.needs for figure in inputs(by_id[need])}
            assert inputs(task.step) <= given


@pytest.mark.req("GR-7")
def test_companies_do_not_share_inputs() -> None:
    both = [MARGIN, MARGIN.model_copy(update={"company": "MVM"})]
    ratios = [task for task in tasks(both) if task.step.kind == "ratio"]
    assert not set(ratios[0].needs) & set(ratios[1].needs)


# Routing


@pytest.mark.req("GR-2")
@pytest.mark.parametrize(
    ("step", "node"),
    [(CASH, "facts"), (MARGIN, "calculate"), (CHANGE, "calculate"), (REASONS, "research")],
)
def test_each_kind_of_step_goes_to_its_node(step: Step, node: str) -> None:
    (task,) = [task for task in tasks([step]) if task.step == step]
    state: State = {"tasks": [task], "results": {need: StepResult() for need in task.needs}}
    assert next_node(state) == node
    assert set(NODE_FOR) == {"fact", "ratio", "change", "narrative"}


@pytest.mark.req("GR-2", "GR-7")
def test_all_steps_run_in_order_also_after_one_without_a_result() -> None:
    state: State = {"tasks": tasks([MARGIN, REASONS]), "results": {}}
    path = []
    while (node := next_node(state)) != "synthesise":
        path.append(node)
        task = open_task(state)
        assert task
        state["results"][task.id] = StepResult(error="failed")
    assert path == ["facts", "facts", "calculate", "research"]


@pytest.mark.req("GR-2")
def test_step_waits_for_what_it_needs() -> None:
    first, second, ratio = tasks([MARGIN])
    state: State = {"tasks": [ratio, first, second], "results": {}}
    assert open_task(state) == first
    state["results"] = {first.id: StepResult()}
    assert open_task(state) == second
    state["results"][second.id] = StepResult()
    assert open_task(state) == ratio


@pytest.mark.req("GR-2")
def test_refused_question_ends_at_once() -> None:
    assert next_node({"answer": Answer(text="", refused=True)}) == END


# Reasons to refuse


@pytest.mark.req("GR-2")
@pytest.mark.parametrize(
    ("question", "written", "reason"),
    [
        ("cash MOL", plan(CASH), None),
        ("test", plan(), "no_question"),
        ("Share price?", plan(outside=("Share price",)), "off_topic"),
        ("OMV's revenue?", plan(others=("OMV",)), "not_covered"),
        ("OMV's cash?", plan(CASH, others=("OMV",)), "not_covered"),
        ("Cash of MOL and OMV?", plan(CASH, others=("OMV",)), None),
        ("MOL's cash in 2019?", plan(CASH), "not_covered"),
        ("MOL's cash in 2019 and 2025?", plan(CASH), None),
        ("MOL's cash every year since 2019", plan(CASH), None),
        ("Cash and share price?", plan(CASH, outside=("share price",)), None),
        ("What is planned for 2030?", plan(REASONS), None),
        ("Revenue in 2030, and why?", plan(CHANGE, REASONS), None),
    ],
)
def test_reason_to_refuse(question: str, written: Plan, reason: str | None) -> None:
    assert refusal(question, written, ["MOL", "MVM"], YEARS) == reason


@pytest.mark.parametrize(
    ("text", "nothing"),
    [("MOL", True), ("mol, MVM?", True), (" ", True), ("cash MOL", False), ("MOL 2025", False)],
)
def test_name_alone_asks_for_nothing(text: str, nothing: bool) -> None:
    assert only_names(text, ["MOL", "MVM"]) == nothing


def test_companies_are_found_as_whole_words() -> None:
    companies = ["ABC", "MOL", "MVM"]
    assert named("Is mvm's debt higher than MOL's?", companies) == ["MOL", "MVM"]
    assert named("How many molecules?", companies) == []


@pytest.mark.req("GR-6")
def test_what_the_reports_do_not_cover_is_named() -> None:
    companies = ["MOL", "MVM"]
    written = plan(CASH, others=("OMV", "Shell", "MOL", "OMV", ""), outside=("bonds",))
    question = "Cash and bonds of MOL and omv since 2019, 2025"
    assert not_covered(question, written, companies, YEARS) == ["OMV", "bonds", "2019"]
    assert not_covered("What is planned for 2030?", plan(REASONS), companies, YEARS) == []
