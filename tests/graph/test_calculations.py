"""Sums, differences and shares of any lines: the model picks the lines, code does the rest."""

from collections.abc import Mapping
from io import BytesIO
from pathlib import Path

import pytest
from openpyxl import load_workbook

from analyst.graph.build import Analyst
from analyst.graph.state import State
from analyst.store import Store
from analyst.types import Calculation
from analyst.workbook import workbook
from tests.graph.scripted import Scripted, written

STORE = Store(Path(__file__).parents[2] / "data" / "analyst.duckdb")
Written = Mapping[str, object]


def line(name: str, year: int = 2025) -> Written:
    return {"line": name, "year": year}


def result(plus: list[Written], minus: list[Written] = [], by: list[Written] = []) -> Written:  # noqa: B006
    return {"plus": plus, "minus": minus, "divided_by": by}


def ask(question: str, *results: Written, missing: list[str] | None = None) -> State:
    plan = written({"asks": question, "kind": "calculation", "years": [2025]})
    formula = {"missing": missing or [], "results": list(results)}
    return Analyst(Scripted(plan, formulas=[formula]), STORE).answer(question)


def only(state: State) -> Calculation:
    (figure,) = state["answer"].figures
    assert isinstance(figure, Calculation)
    return figure


OTHER = result([line("MOL: Other non-current assets"), line("MOL: Other current assets")])


@pytest.mark.req("TL-6")
def test_two_lines_without_a_name_of_their_own_are_added() -> None:
    state = ask("What are MOL's current and non-current 'other' assets in total?", OTHER)
    text = state["answer"].text
    assert "HUF 232,818 million" in text
    for part in ("HUF 76,576 million", "HUF 156,242 million", "PDF page 199"):
        assert part in text
    nodes = [timing.node for timing in state["timings"]]
    assert nodes == ["plan", "facts", "facts", "calculate", "synthesise", "verify"]


@pytest.mark.req("TL-6")
def test_lines_of_two_companies_and_far_apart_pages() -> None:
    both = result(
        [line("MOL: Property, plant and equipment"), line("MVM: Property, plant and equipment")]
    )
    state = ask("What is the property, plant and equipment of MOL and MVM together?", both)
    text = state["answer"].text
    assert "HUF 7,371,005 million" in text
    assert "MOL annual report 2025, PDF page 199" in text
    assert "MVM annual report 2025, PDF page 8" in text
    assert only(state).company == "MOL and MVM"


@pytest.mark.req("TL-6")
@pytest.mark.parametrize(
    ("question", "amount"),
    [
        ("What share of MOL's revenue in 2025 went into staff?", "5.7%"),
        ("How many times MOL's staff costs is its revenue?", "0.06"),
    ],
)
def test_division_is_a_share_or_a_multiple(question: str, amount: str) -> None:
    staff = result([line("MOL: Employee benefits expense")], by=[line("MOL: Net sales")])
    assert only(ask(question, staff)).amount == amount


@pytest.mark.req("TL-6")
def test_payments_count_as_amounts_whatever_their_printed_sign() -> None:
    """Printed (560,059) and (215,057): what is left of 976,803 after both is 201,687."""
    left = result(
        [line("MOL: Cash flows from operations")],
        [line("MOL: Capital expenditures"), line("MOL: Dividends paid to owners of parent")],
    )
    state = ask("What was left of MOL's operating cash flow after capex and dividends?", left)
    assert "HUF 201,687 million" in state["answer"].text


@pytest.mark.req("TL-6")
def test_payments_without_a_name_count_as_amounts_too() -> None:
    net = result([line("MOL: Proceeds from borrowings")], [line("MOL: Repayments of borrowings")])
    assert only(ask("MOL's new borrowings less repayments?", net)).amount == "HUF -61,874 million"


@pytest.mark.req("TL-6")
def test_a_year_beside_another_year() -> None:
    change = result(
        [line("MVM: Staff costs")],
        [line("MVM: Staff costs", 2024)],
    )
    state = ask("By how much did MVM's staff costs differ between 2024 and 2025?", change)
    assert "HUF 51,310 million" in state["answer"].text


@pytest.mark.req("TL-6")
def test_same_sum_for_every_year_that_is_asked_for() -> None:
    state = ask("MOL's current and non-current 'other' assets together in 2024 and 2025?", OTHER)
    amounts = [figure.amount for figure in state["answer"].figures]
    assert amounts == ["HUF 215,807 million", "HUF 232,818 million"]


@pytest.mark.req("TL-6")
def test_nothing_is_added_up_if_a_part_is_missing() -> None:
    """A part from the text has no check, so it is searched for and not added."""
    state = ask(
        "What is MOL's revenue without that of its shops in 2025?",
        result([line("MOL: Net sales")]),
        missing=["revenue of the shops"],
    )
    assert not any(isinstance(f, Calculation) for f in state["answer"].figures)
    assert [step.kind for step in state["plan"].steps] == ["fact", "narrative"]
    assert "HUF 8,696,283 million" in state["answer"].text


@pytest.mark.req("TL-6")
def test_one_line_alone_is_looked_up() -> None:
    state = ask(
        "MOL's employee benefits in 2025?", result([line("MOL: Employee benefits expense")])
    )
    assert [step.kind for step in state["plan"].steps] == ["fact"]
    assert "HUF 499,012 million" in state["answer"].text


@pytest.mark.req("TL-6", "UI-6")
def test_sum_is_a_formula_in_the_spreadsheet() -> None:
    question = "What was left of MOL's operating cash flow after capex?"
    left = result([line("MOL: Cash flows from operations")], [line("MOL: Capital expenditures")])
    book = load_workbook(BytesIO(workbook(question, ask(question, left)["answer"])))
    (cell,) = [row[3].value for row in book["Calculations"].iter_rows(min_row=2)]
    assert cell == "=Figures!D2-ABS(Figures!D3)"


@pytest.mark.req("TL-6")
def test_net_cost_that_is_printed_as_a_loss_is_taken_away() -> None:
    """Printed -132,144 under "Net finance costs": 474,369 less this cost is 342,225."""
    left = result([line("MVM: Operating profit")], [line("MVM: Net finance costs")])
    state = ask("What is left of MVM's operating profit after net finance costs?", left)
    assert only(state).amount == "HUF 342,225 million"


@pytest.mark.req("TL-6")
def test_formula_of_a_known_ratio_is_that_ratio() -> None:
    net = result(
        [line("MOL: Long-term debt"), line("MOL: Short-term debt")],
        [line("MOL: Cash and cash equivalents")],
    )
    state = ask("What do MOL's long-term and short-term debt less its cash add up to?", net)
    assert only(state).label == "net debt"


@pytest.mark.req("TL-6")
def test_line_that_no_sum_checks_is_not_calculated_with() -> None:
    per_share = result(
        [line("MOL: Diluted earnings per share attributable to owners of the parent (HUF)")],
        by=[line("MOL: Net sales")],
    )
    state = ask("MOL's diluted earnings per share divided by its sales?", per_share)
    assert not any(isinstance(f, Calculation) for f in state["answer"].figures)
    assert "is not covered by any check" in state["answer"].text


def test_every_line_has_one_name() -> None:
    for company in STORE.companies:
        names = [one.name for one in STORE.lines[company]]
        assert len(names) == len(set(names))
        for one in STORE.lines[company]:
            years = [y for y in STORE.years if STORE.versions(company, one.key, y)]
            assert years, one.name


def test_same_label_in_two_places_gets_its_place_as_well() -> None:
    names = {one.name for one in STORE.lines["MVM"]}
    assert "Derivative financial assets" not in names
    assert "Derivative financial assets (in Non-current assets)" in names
    assert "Derivative financial assets (in Current assets)" in names
