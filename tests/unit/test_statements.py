"""What code says about figures: every sentence has to be true for the printed values."""

from pathlib import Path

import pytest

from analyst.ratios import Ratio
from analyst.statements import statements
from analyst.store import Store
from analyst.tools import compute_ratio, explain_change
from analyst.types import Calculation, Change, Fact, Item

STORE = Store(Path(__file__).parents[2] / "data" / "analyst.duckdb")


def fact(company: str, item: Item, year: int = 2025) -> Fact:
    found = STORE.fact(company, item, year)
    assert found is not None
    return found


def ratio(company: str, name: Ratio, year: int = 2025) -> Calculation:
    return compute_ratio(STORE, company, name, [year]).calculations[0]


def change(company: str, name: Item | Ratio) -> Change:
    return explain_change(STORE, company, name, [2024, 2025]).changes[0]


@pytest.mark.req("UI-1")
def test_ratio_says_which_side_is_higher() -> None:
    """The model saw 0.76 and wrote that the debt was higher than the equity."""
    found = statements([ratio("MVM", "debt_to_equity")], "Is MVM's debt higher than its equity?")
    assert found == ["MVM's equity was higher than its total debt in 2025."]


def test_two_companies_and_two_lines_are_compared() -> None:
    cash = [fact("MVM", "cash"), fact("MOL", "cash")]
    assert statements(cash) == ["MOL's cash was higher than MVM's in 2025."]
    lines = [fact("MOL", "total_liabilities"), fact("MOL", "equity")]
    question = "Is MOL's equity higher than its liabilities?"
    assert statements(lines, question) == [
        "MOL's equity was higher than its total liabilities in 2025."
    ]
    assert statements(lines, "MOL's equity and liabilities") == [], "nobody asked to compare"


def test_years_are_compared_in_their_order() -> None:
    revenue = [fact("MOL", "revenue", year) for year in (2025, 2023, 2024)]
    assert statements(revenue) == [
        "MOL's revenue fell from 2023 to 2025.",
        "MOL's revenue rose from 2023 to 2024.",
        "MOL's revenue fell from 2024 to 2025.",
    ]


def test_figures_of_other_years_or_units_are_not_compared() -> None:
    assert statements([fact("MOL", "cash", 2024), fact("MVM", "cash")], "higher?") == []
    assert statements([fact("MOL", "earnings_per_share"), fact("MOL", "cash")], "higher?") == []


@pytest.mark.parametrize("name", ["capital_expenditure", "dividends_paid"])
def test_payment_printed_as_a_negative_number_rises_with_its_amount(name: Item) -> None:
    old, new = fact("MOL", name, 2024), fact("MOL", name)
    verb = "rose" if abs(new.value) > abs(old.value) else "fell"
    (found,) = statements([old, new])
    assert found.split(name.replace("_", " "))[1] == f" {verb} from 2024 to 2025."


def test_negative_cash_flow_has_no_direction() -> None:
    """Of an outflow, "rose" could mean more or less money paid."""
    assert statements([change("MOL", "investing_cash_flow")]) == [
        "MOL's investing cash flow changed from 2024 to 2025."
    ]


def test_sign_is_said_only_if_it_matters() -> None:
    profit = [fact("MVM", "net_profit")]
    positive = "MVM's net profit was positive in 2025."
    assert statements(profit, "Is the net profit positive?") == [positive]
    assert statements(profit, "What was the net profit?") == []
    loss = profit[0].model_copy(update={"value": -profit[0].value})
    assert statements([loss]) == ["MVM's net profit was negative in 2025."]


@pytest.mark.parametrize(
    ("question", "said"),
    [
        ("Is MOL's leverage above 3?", "MOL's net debt to EBITDA was below 3 in 2025."),
        ("Is it under 0.5x in 2025?", "MOL's net debt to EBITDA was above 0.5 in 2025."),
    ],
)
def test_limit_in_the_question_is_compared(question: str, said: str) -> None:
    assert said in statements([ratio("MOL", "net_debt_to_ebitda")], question)


def test_limit_in_percent_is_for_percentages_only() -> None:
    question = "Is the margin above 10%?"
    assert statements([ratio("MVM", "operating_margin")], question) == [
        "MVM's operating margin was above 10% in 2025."
    ]
    assert not any("10" in s for s in statements([ratio("MVM", "current_ratio")], question))
