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
    FactStep,
    NarrativeStep,
    RatioStep,
    Step,
    WrittenFigure,
    inputs,
    plan_for,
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
    assert len(objects) == 6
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


def test_no_name_is_both_a_line_and_a_ratio() -> None:
    assert not set(get_args(Item)) & set(RATIOS)


def test_lines_are_those_the_company_files_name() -> None:
    named = set()
    for path in COMPANY_FILES.glob("*.yaml"):
        company = yaml.safe_load(path.read_text(encoding="utf-8"))
        items = {name for statement in company["items"].values() for name in statement}
        assert set(company["remarks"]) <= items
        named |= items
    assert named == set(get_args(Item))


def test_every_ratio_is_defined() -> None:
    assert set(RATIOS) == set(get_args(Ratio))


# Tidy up


def test_steps_that_differ_only_in_the_years_are_joined() -> None:
    older = CASH.model_copy(update={"years": [2024, 2023]})
    assert tidy([CASH, older]) == [CASH.model_copy(update={"years": [2023, 2024, 2025]})]


def test_searches_for_different_topics_stay_apart() -> None:
    other = REASONS.model_copy(update={"topic": "risks"})
    assert tidy([REASONS, other]) == [REASONS, other]


def test_figure_asked_for_beside_its_change_stays() -> None:
    """A change is no answer to "how high was it"."""
    revenue = FactStep(company="MVM", item="revenue", years=[2025])
    assert tidy([revenue, CHANGE]) == [revenue, CHANGE]


def test_figure_that_is_also_an_input_of_a_ratio_stays() -> None:
    """A ratio shows its inputs as sources only, so a figure asked for would be lost."""
    profit = FactStep(company="MOL", item="operating_profit", years=[2025])
    assert tidy([profit, MARGIN, CASH]) == [profit, MARGIN, CASH]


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


@pytest.mark.req("TL-3")
def test_searches_in_the_same_reports_are_one_task() -> None:
    """Each search costs two calls of the model, so three topics would take three times as long."""
    risks = REASONS.model_copy(update={"topic": "risks"})
    other_year = REASONS.model_copy(update={"years": [2024]})
    found = [task.step for task in tasks([REASONS, risks, REASONS, other_year])]
    topics = [(step.topic, step.years) for step in found if isinstance(step, NarrativeStep)]
    assert topics == [(f"{REASONS.topic}; risks", REASONS.years), (REASONS.topic, [2024])]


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
    assert set(NODE_FOR) == {"fact", "ratio", "change", "calculation", "narrative"}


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
