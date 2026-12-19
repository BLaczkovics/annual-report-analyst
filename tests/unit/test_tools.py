"""Figures, ratios and changes against calculations made by hand from the printed reports."""

import shutil
from decimal import Decimal
from pathlib import Path
from typing import Any

import duckdb
import pytest
import yaml

from analyst.cite import cite, notes
from analyst.ratios import RATIOS, Definition, Ratio
from analyst.store import Store
from analyst.tools import compute_ratio, explain_change, lookup_fact
from analyst.types import Calculation, Change, Item, rounded

ROOT = Path(__file__).parents[2]
DATABASE = ROOT / "data" / "analyst.duckdb"
BY_HAND: dict[str, list[dict[str, Any]]] = yaml.safe_load(
    (ROOT / "tests" / "by_hand" / "calculations.yaml").read_text(encoding="utf-8")
)
MILLION = 10**6


def name(case: dict[str, Any]) -> str:
    return "-".join(str(case[key]) for key in ("company", "year", "ratio") if key in case)


@pytest.fixture(scope="module")
def store() -> Store:
    return Store(DATABASE)


@pytest.fixture
def changed(tmp_path: Path) -> Any:
    """The database after a change, so that a fault can be put into it."""

    def change(sql: str) -> Store:
        path = Path(shutil.copy(DATABASE, tmp_path / "changed.duckdb"))
        with duckdb.connect(str(path)) as db:
            db.execute(sql)
        return Store(path)

    return change


def ratio(store: Store, company: str, which: Ratio, year: int) -> Calculation:
    (result,) = compute_ratio(store, company, which, [year]).calculations
    return result


def shown(calculation: Calculation) -> str:
    """As in the table made by hand, which leaves out the unit of money."""
    return calculation.amount.removeprefix("HUF ").removesuffix(" million")


# Look up


@pytest.mark.req("TL-1")
def test_lookup_gives_value_unit_page_and_status(store: Store) -> None:
    (fact,) = lookup_fact(store, "MOL", "revenue", [2025]).facts
    assert (fact.amount, fact.page_pdf, fact.status) == ("HUF 8,696,283 million", 197, "validated")


@pytest.mark.req("TL-1")
@pytest.mark.parametrize(
    ("company", "item", "printed", "page"),
    [
        ("MOL", "receivables", "894,131", 199),
        ("MVM", "receivables", "838,987", 8),
        ("MOL", "payables", "805,499", 199),
        ("MVM", "payables", "462,189", 9),
        ("MOL", "dividends_paid", "(215,057)", 201),
        ("MVM", "dividends_paid", "-345,047", 12),
        ("MOL", "cash_flow_before_working_capital", "922,729", 201),
        ("MVM", "cash_flow_before_working_capital", "753,683", 11),
        ("MOL", "earnings_per_share", "398.08", 197),
    ],
)
def test_lines_analysts_ask_for_have_a_name(
    store: Store, company: str, item: Item, printed: str, page: int
) -> None:
    (fact,) = lookup_fact(store, company, item, [2025]).facts
    assert (fact.printed, fact.page_pdf) == (printed, page)


@pytest.mark.req("TL-1", "GR-6")
def test_line_that_a_company_does_not_print_is_missing(store: Store) -> None:
    result = lookup_fact(store, "MVM", "earnings_per_share", [2025])
    assert (result.facts, result.missing) == ([], ["MVM, earnings per share, 2025"])


@pytest.mark.req("TL-1", "TL-4")
def test_figure_that_failed_its_checks_is_not_given(changed: Any) -> None:
    broken = changed("""
        UPDATE checks SET passed = false WHERE report_id = 'mol-2025' AND year = 2025
            AND rule LIKE 'Total assets = Total non%';
        UPDATE facts SET status = 'failed' WHERE report_id = 'mol-2025' AND year = 2025
            AND item = 'total_assets'
    """)
    result = lookup_fact(broken, "MOL", "total_assets", [2025])
    assert result.figures == []
    (error,) = result.errors
    assert "PDF page 199" in error
    assert "Total assets = Total non-current assets + Total current assets" in error


def test_figure_without_a_check_says_so_in_the_answer(store: Store) -> None:
    (fact,) = lookup_fact(store, "MOL", "earnings_per_share", [2025]).facts
    assert cite(fact).startswith("HUF 398.08 (MOL annual report 2025, PDF page 197; no sum")


# Ratios


@pytest.mark.req("TL-2")
@pytest.mark.parametrize("case", BY_HAND["ratios"], ids=name)
def test_ratio_as_calculated_by_hand(store: Store, case: dict[str, Any]) -> None:
    found = ratio(store, case["company"], case["ratio"], case["year"])
    assert shown(found) == case["result"]
    assert {fact.report for fact in found.inputs} == {
        f"{case['company']} annual report {case['report']}"
    }


def test_every_ratio_is_in_the_table_made_by_hand() -> None:
    assert {case["ratio"] for case in BY_HAND["ratios"]} == set(RATIOS)


@pytest.mark.req("TL-2")
@pytest.mark.parametrize("case", BY_HAND["reported_ebitda"], ids=name)
def test_ebitda_is_what_the_companies_report_themselves(store: Store, case: dict[str, Any]) -> None:
    assert shown(ratio(store, case["company"], "ebitda", case["year"])) == case["value"]


@pytest.mark.req("TL-2", "ING-5")
def test_changed_figures_give_both_results_the_later_one_first(store: Store) -> None:
    by_hand = {case["ratio"]: case["result"] for case in BY_HAND["originals"]}
    for which in RATIOS:
        found = ratio(store, "MVM", which, 2024)
        assert (shown(found.original) if found.original else None) == by_hand.get(which), which
    text = cite(ratio(store, "MVM", "current_ratio", 2024))
    assert text == (
        "1.17 (MVM annual report 2025, PDF pages 8 and 9; 1.15 on the figures first published,"
        " MVM annual report 2024, PDF pages 8 and 9)"
    )


@pytest.mark.req("TL-2")
def test_net_debt_is_debt_minus_cash_and_the_definition_is_shown(store: Store) -> None:
    found = ratio(store, "MVM", "net_debt", 2025)
    assert found.amount == "HUF 1,290,888 million"
    assert [fact.printed for fact in found.inputs] == ["1,254,617", "307,301", "271,030"]
    text = " ".join(notes([found]))
    assert "Net debt = long term debt + short term debt - cash." in text
    assert "MVM, long term debt: without lease liabilities" in text


def test_formula_in_words_has_brackets_where_they_are_needed() -> None:
    assert RATIOS["net_debt_to_ebitda"].formula == (
        "(long term debt + short term debt - cash) / (operating profit + depreciation)"
    )
    assert RATIOS["operating_margin"].formula == "operating profit / revenue"
    mixed = Definition("", "times", ("equity",), ("cash",), ("revenue",))
    assert mixed.formula == "(equity - cash) / revenue"


@pytest.mark.req("TL-4")
def test_missing_input_is_named(store: Store, changed: Any) -> None:
    (error,) = compute_ratio(store, "MOL", "current_ratio", [2022]).errors
    assert "for 2022 cannot be calculated" in error
    assert "current assets, current liabilities" in error
    without = changed("DELETE FROM facts WHERE item = 'cash' AND year = 2025")
    result = compute_ratio(without, "MVM", "net_debt", [2025])
    assert result.calculations == []
    assert result.errors[0].endswith(": cash.")


@pytest.mark.req("TL-4")
@pytest.mark.parametrize("status", ["failed", "unchecked"])
def test_input_without_a_passed_check_is_refused_by_name(changed: Any, status: str) -> None:
    broken = changed(
        f"UPDATE facts SET status = '{status}' WHERE item = 'cash' AND report_id = 'mol-2025'"
    )
    result = compute_ratio(broken, "MOL", "net_debt", [2023, 2025])
    assert [found.year for found in result.calculations] == [2023], "the other year is not lost"
    (error,) = result.errors
    assert "Cash and cash equivalents, 2025" in error


@pytest.mark.req("TL-2")
def test_inputs_of_one_ratio_never_come_from_two_reports(changed: Any) -> None:
    partly = changed("DELETE FROM facts WHERE item = 'current_assets' AND report_id = 'mvm-2025'")
    found = ratio(partly, "MVM", "current_ratio", 2024)
    assert {fact.report for fact in found.inputs} == {"MVM annual report 2024"}
    assert found.amount == "1.15"


@pytest.mark.req("TL-4")
def test_ratio_to_something_not_above_zero_is_refused(changed: Any) -> None:
    loss = changed("UPDATE facts SET value = -value WHERE item = 'profit_before_tax'")
    (error,) = compute_ratio(loss, "MOL", "effective_tax_rate", [2025]).errors
    assert "profit before tax is not above zero" in error


def test_half_is_rounded_up_as_by_hand() -> None:
    assert [rounded(Decimal(v), 2) for v in ("0.125", "-0.125", "1234.5")] == [
        "0.13",
        "-0.13",
        "1,234.50",
    ]


# Changes


def change(store: Store, company: str, item: Item, before: int, after: int) -> Change:
    (found,) = explain_change(store, company, item, [before, after]).changes
    return found


@pytest.mark.req("TL-5")
@pytest.mark.parametrize(
    "case", BY_HAND["changes"], ids=lambda c: f"{c['company']}-{c['result']}-{c['to']}"
)
def test_change_and_its_parts_as_calculated_by_hand(store: Store, case: dict[str, Any]) -> None:
    found = change(store, case["company"], case["result"], case["from"], case["to"])
    assert f"{found.value / MILLION:,.0f}" == case["change"]
    assert found.share is not None
    assert f"{rounded(found.share * 100, 1)}%" == case["percent"]
    effects = sorted(f"{part.effect / MILLION:,.0f}" for part in found.parts)
    assert effects == sorted(case["parts"].values())
    labels = {label.split(" (")[0].rstrip("*").casefold() for label in case["parts"]}
    assert {p.new.label.split(" (")[0].rstrip("*").casefold() for p in found.parts} == labels


@pytest.mark.req("TL-5")
@pytest.mark.parametrize("company", ["MOL", "MVM"])
@pytest.mark.parametrize("years", [(2023, 2024), (2024, 2025)])
def test_parts_of_every_line_add_up_to_its_change(
    store: Store, company: str, years: tuple[int, int]
) -> None:
    explained = 0
    with duckdb.connect(str(DATABASE), read_only=True) as db:
        items = db.execute(
            "SELECT DISTINCT item FROM facts WHERE item IS NOT NULL AND status != 'unchecked'"
            " AND starts_with(id, lower(?)) ORDER BY item", [company]
        ).fetchall()  # fmt: skip
    for (item,) in items:
        found = change(store, company, item, *years)
        assert found.old.report == found.new.report
        if found.parts:
            explained += 1
            assert sum(part.effect for part in found.parts) == found.value, item
    assert explained > 12


@pytest.mark.req("TL-5")
def test_cost_that_rises_counts_against_the_result(store: Store) -> None:
    parts = {p.new.label: p for p in change(store, "MOL", "operating_profit", 2024, 2025).parts}
    depreciation = parts["Depreciation, depletion, amortisation and impairment"]
    assert (depreciation.new.printed, depreciation.old.printed) == ("641,294", "506,442")
    assert depreciation.effect == -134_852 * MILLION


@pytest.mark.req("TL-5")
def test_owners_of_a_profit_are_not_taken_for_its_reasons(store: Store) -> None:
    for company in ("MOL", "MVM"):
        for part in change(store, company, "net_profit", 2023, 2024).parts:
            assert "owners" not in part.new.label.casefold()
            assert "non-controlling" not in part.new.label.casefold()


@pytest.mark.req("TL-5")
def test_restated_year_is_compared_within_one_report(store: Store) -> None:
    found = change(store, "MVM", "total_assets", 2024, 2025)
    assert (found.old.printed, found.new.printed) == ("5,704,646", "5,717,106")
    assert change(store, "MVM", "total_assets", 2023, 2024).new.printed == "5,975,709"


@pytest.mark.req("TL-5")
def test_longer_period_goes_year_by_year_and_then_from_end_to_end(store: Store) -> None:
    found = explain_change(store, "MOL", "revenue", [2023, 2025]).changes
    assert [c.year for c in found] == ["2023 to 2024", "2024 to 2025", "2023 to 2025"]
    assert sum(c.value for c in found[:2]) == found[2].value


@pytest.mark.req("TL-4", "TL-5")
def test_change_without_both_years_is_refused(store: Store, changed: Any) -> None:
    (error,) = explain_change(store, "MOL", "revenue", [2022, 2023]).errors
    assert "from 2022 to 2023 cannot be calculated" in error
    broken = changed("UPDATE facts SET status = 'failed' WHERE item = 'revenue' AND year = 2024")
    (error,) = explain_change(broken, "MOL", "revenue", [2024, 2025]).errors
    assert "Net sales, 2024, did not pass its checks" in error


@pytest.mark.req("TL-5")
def test_direction_and_size_of_a_change_in_words(store: Store) -> None:
    fall = change(store, "MOL", "operating_profit", 2024, 2025)
    assert (fall.label, fall.amount) == (
        "Decrease in Profit from operation",
        "HUF 148,384 million (25.4%)",
    )
    # A payment is printed as a negative number. The change is that of the amount paid.
    paid = change(store, "MOL", "capital_expenditure", 2024, 2025)
    assert (paid.label, paid.amount) == (
        "Decrease in Capital expenditures",
        "HUF 38,958 million (6.5%)",
    )
    dividend = change(store, "MVM", "dividends_paid", 2024, 2025)
    assert dividend.label == "Increase in Dividends, interim dividends paid"
    # For any other negative line, "increase" could mean both.
    investing = change(store, "MOL", "investing_cash_flow", 2024, 2025)
    assert investing.label == "Change in Cash flows used in investing activities"
    assert investing.amount == "HUF -135,928 million"


def test_lines_not_named_are_added_up(store: Store) -> None:
    found = change(store, "MOL", "operating_profit", 2024, 2025)
    (moved, *_) = notes([found])
    assert moved.startswith(
        "What moved Profit from operation of MOL, 2024 to 2025: Raw materials and consumables used"
        " HUF +687,005 million; Net sales HUF -482,394 million;"
    )
    assert f"{len(found.parts) - 5} other lines together HUF " in moved
