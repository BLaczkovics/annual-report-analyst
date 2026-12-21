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


def test_company_that_paid_more_has_the_larger_outflow() -> None:
    """MVM's was "higher", because -360 is more than -648."""
    figures = [fact("MOL", "investing_cash_flow"), fact("MVM", "investing_cash_flow")]
    assert statements(figures) == ["MOL's investing cash outflow was larger than MVM's in 2025."]
    lines = [fact("MOL", "financing_cash_flow"), fact("MOL", "investing_cash_flow")]
    assert statements(lines, "Is one larger?") == [
        "MOL's investing cash outflow was larger than its financing cash outflow in 2025."
    ]


def test_two_lines_are_compared_for_two_companies_and_years() -> None:
    figures = [
        fact(company, item, year)
        for company in ("MOL", "MVM")
        for item in ("equity", "total_liabilities")
        for year in (2024, 2025)
    ]
    found = statements(figures, "Was equity higher than liabilities at both in 2024 and 2025?")
    assert "MVM's total liabilities were higher than its equity in 2025." in found
    assert "MOL's equity was higher than its total liabilities in 2024." in found
    assert not any("2025" in s and "2024" in s and "higher" in s for s in found)


def test_same_value_is_the_same_and_no_move() -> None:
    cash = fact("MOL", "cash")
    other = cash.model_copy(update={"company": "MVM"})
    assert statements([cash, other]) == ["MOL's cash was the same as MVM's in 2025."]
    before = cash.model_copy(update={"year": 2024})
    assert statements([before, cash]) == ["MOL's cash did not change from 2024 to 2025."]


def test_ratio_between_one_and_two_has_the_larger_top() -> None:
    assert statements([ratio("MOL", "current_ratio")], "Do current assets exceed the rest?") == [
        "MOL's current assets were higher than its current liabilities in 2025."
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
        ("Is MOL's leverage above 1, and why?", "MOL's net debt to EBITDA was below 1 in 2025."),
        ("Is it above 0.63?", "MOL's net debt to EBITDA was about 0.63 in 2025."),
        ("Our covenant is 3.5x, is it met?", "MOL's net debt to EBITDA was below 3.5 in 2025."),
    ],
)
def test_limit_in_the_question_is_compared(question: str, said: str) -> None:
    assert said in statements([ratio("MOL", "net_debt_to_ebitda")], question)


@pytest.mark.parametrize(
    "question",
    [
        "What are the top 3 risks, and how did IFRS 16 change it by 31 December 2025?",
        "Did it fall by more than 2 in 2025?",
        "Is the current ratio above 1.5, and how high is leverage?",
    ],
)
def test_other_numbers_are_no_limit(question: str) -> None:
    found = statements([ratio("MOL", "net_debt_to_ebitda")], question)
    assert not any(" below " in s or " above " in s for s in found)


def test_limit_belongs_to_the_ratio_before_it() -> None:
    figures = [ratio("MOL", "net_debt_to_ebitda"), ratio("MOL", "current_ratio")]
    found = statements(figures, "Is MOL's leverage above 1, and its current ratio above 1.5?")
    limits = [s for s in found if "above" in s or "below" in s]
    assert limits == [
        "MOL's net debt to EBITDA was below 1 in 2025.",
        "MOL's current ratio was below 1.5 in 2025.",
    ]


def test_limit_below_zero_keeps_its_sign() -> None:
    found = statements([ratio("MOL", "operating_margin")], "Is the margin above -5%?")
    assert found == ["MOL's operating margin was above -5% in 2025."]


def test_limit_in_percent_is_for_percentages_only() -> None:
    question = "Is the margin above 10%?"
    assert statements([ratio("MVM", "operating_margin")], question) == [
        "MVM's operating margin was above 10% in 2025."
    ]
    assert not any("10" in s for s in statements([ratio("MVM", "current_ratio")], question))
