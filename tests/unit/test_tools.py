"""Figures, ratios and changes against calculations made by hand from the printed reports."""

import shutil
from decimal import Decimal
from pathlib import Path
from typing import Any

import duckdb
import pytest
import yaml

from analyst.cite import cite, inputs, notes
from analyst.ratios import RATIOS, Definition, Ratio
from analyst.store import Store
from analyst.tools import compute_ratio, explain_change, lookup_fact
from analyst.types import Calculation, Change, Fact, Item, rounded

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
        path = Path(shutil.copy(DATABASE, tmp_path / f"{len(list(tmp_path.iterdir()))}.duckdb"))
        with duckdb.connect(str(path)) as db:
            db.execute(sql)
        return Store(path)

    return change


def ratio(store: Store, company: str, which: Ratio, year: int) -> Calculation:
    (result,) = compute_ratio(store, company, which, [year]).calculations
    return result


def shown(calculation: Fact | Calculation) -> str:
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
    assert cite(fact) == (
        "HUF 398.08 (Basic earnings per share attributable to owners of the parent (HUF) 2025,"
        " MOL annual report 2025, PDF page 197; no sum in the report checks this figure)"
    )


@pytest.mark.req("TL-1")
@pytest.mark.parametrize("case", BY_HAND["lines"], ids=lambda c: f"{c['company']}-{c['line']}")
def test_line_as_read_by_hand(store: Store, case: dict[str, Any]) -> None:
    (fact,) = lookup_fact(store, case["company"], case["line"], [case["year"]]).facts
    assert (fact.printed, fact.page_pdf) == (case["value"], case["pdf_page"])


@pytest.mark.req("TL-1", "ING-5", "GR-4")
def test_changed_figure_is_shown_with_the_one_first_published(store: Store) -> None:
    (fact,) = lookup_fact(store, "MVM", "total_assets", [2024]).facts
    assert cite(fact) == (
        "HUF 5,704,646 million (Total assets 2024, MVM annual report 2025, PDF page 8; restated,"
        " first published as 5,975,709)"
    )


@pytest.mark.req("TL-1", "ING-5")
def test_years_before_and_after_a_restatement_are_not_fully_comparable(store: Store) -> None:
    (note,) = lookup_fact(store, "MVM", "current_liabilities", [2023, 2025]).notes
    assert "MVM changed its figures for 2024 in a later report (current liabilities)" in note
    assert "2023" in note
    assert lookup_fact(store, "MVM", "current_liabilities", [2024, 2025]).notes == []
    assert lookup_fact(store, "MVM", "cash", [2023, 2025]).notes == [], "cash was not changed"
    (note,) = compute_ratio(store, "MVM", "current_ratio", [2023, 2025]).notes
    assert "(current assets, current liabilities)" in note
    assert compute_ratio(store, "MOL", "current_ratio", [2023, 2025]).notes == []


@pytest.mark.req("TL-1", "ING-5")
def test_years_from_one_report_are_comparable(store: Store, changed: Any) -> None:
    misread = changed("""
        UPDATE facts SET status = 'failed', value = 1
        WHERE id = 'mol-2024/income_statement/0/2024'
    """)
    assert lookup_fact(misread, "MOL", "revenue", [2023, 2025]).notes == [], "MOL changed nothing"
    partly = changed("DELETE FROM facts WHERE item = 'current_assets' AND report_id = 'mvm-2025'")
    notes_ = compute_ratio(partly, "MVM", "current_ratio", [2023, 2024]).notes
    assert not any("not fully comparable" in note for note in notes_), "both are first published"
    (note,) = lookup_fact(store, "MVM", "total_assets", [2023, 2025]).notes
    assert "Those for 2023 are from before that change" in note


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
        "1.17 (current ratio 2024, MVM annual report 2025, PDF pages 8 and 9; 1.15 on the figures"
        " first published, MVM annual report 2024, PDF pages 8 and 9)"
    )


@pytest.mark.req("TL-2")
def test_net_debt_is_debt_minus_cash_and_the_definition_is_shown(store: Store) -> None:
    found = ratio(store, "MVM", "net_debt", 2025)
    assert found.amount == "HUF 1,290,888 million"
    assert [fact.printed for fact in found.inputs] == ["1,254,617", "307,301", "271,030"]
    text = " ".join(notes([found]))
    assert "Net debt = long term debt + short term debt - cash." in text
    assert "long term debt and short term debt (without lease liabilities)" in text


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
    (note,) = compute_ratio(partly, "MVM", "current_ratio", [2024]).notes
    assert "current liabilities" in note
    assert "changed in a later report" in note


@pytest.mark.req("TL-2", "TL-4")
def test_misread_later_figure_is_not_called_a_change_of_the_company(changed: Any) -> None:
    broken = changed("""
        UPDATE facts SET status = 'failed', value = 1 WHERE item = 'current_assets'
            AND report_id = 'mvm-2025' AND year = 2024;
        DELETE FROM facts WHERE item = 'current_liabilities' AND report_id = 'mvm-2025'
    """)
    assert compute_ratio(broken, "MVM", "current_ratio", [2024]).notes == []


@pytest.mark.req("TL-2", "ING-5")
def test_original_is_shown_whatever_the_status_says(changed: Any) -> None:
    """A third report that repeats the changed figure makes it `validated` again."""
    later = changed("UPDATE facts SET status = 'validated' WHERE report_id = 'mvm-2025'")
    original = ratio(later, "MVM", "current_ratio", 2024).original
    assert original is not None
    assert original.amount == "1.15"


@pytest.mark.req("TL-2")
def test_costs_count_the_same_however_they_are_printed(changed: Any) -> None:
    printed = changed(
        "UPDATE facts SET value = -value WHERE item IN ('depreciation', 'interest_paid')"
    )
    assert ratio(printed, "MOL", "ebitda", 2025).amount == "HUF 1,077,782 million"
    assert ratio(printed, "MOL", "ebitda_to_interest_paid", 2025).amount == "33.15"
    credit = changed("UPDATE facts SET value = -value WHERE item = 'income_tax'")
    (error,) = compute_ratio(credit, "MOL", "effective_tax_rate", [2025]).errors
    assert "income tax is not above zero" in error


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
    assert rounded(Decimal("-0.04"), 1) == "0.0", "no minus before a zero"


# Changes


def change(store: Store, company: str, item: Item | Ratio, before: int, after: int) -> Change:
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
def test_expense_that_became_an_income_has_no_percentage(store: Store) -> None:
    """MOL's net finance expense of 66,916 became an income of 22,396: no change of 66.5%."""
    by_year = {
        fact.year: fact
        for fact in store._facts("WHERE f.label = 'Total finance expense, net' ORDER BY f.year", [])
    }
    found = Change(old=by_year[2024], new=by_year[2025])
    assert (found.old.value / MILLION, found.new.value / MILLION) == (
        Decimal(-66_916),
        Decimal(22_396),
    )
    assert (found.share, found.direction) == (None, None)
    assert found.growth / MILLION == 89_312, "the table says the same as the sentence"
    assert found.amount == "HUF +89,312 million"
    assert found.label == "Change in Total finance expense, net"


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
        assert len({fact.report for fact in inputs(found)}) == 1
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
    assert [fact.printed for fact in inputs(found)] == ["5,704,646", "5,717,106"]
    assert inputs(change(store, "MVM", "total_assets", 2023, 2024))[1].printed == "5,975,709"


@pytest.mark.req("TL-5")
def test_longer_period_goes_year_by_year_and_then_from_end_to_end(store: Store) -> None:
    found = explain_change(store, "MOL", "revenue", [2023, 2025]).changes
    assert [c.year for c in found] == ["2023 to 2024", "2024 to 2025", "2023 to 2025"]
    assert sum(c.value for c in found[:2]) == found[2].value


@pytest.mark.req("TL-5", "ING-5")
def test_period_across_a_restatement_gets_no_total(store: Store) -> None:
    """The two steps do not join up: the first ends at another figure than the second starts."""
    result = explain_change(store, "MVM", "total_assets", [2023, 2025])
    assert [c.year for c in result.changes] == ["2023 to 2024", "2024 to 2025"]
    assert any("from 2023 to 2025 is not given" in note for note in result.notes)


@pytest.mark.req("TL-5", "ING-5")
def test_change_on_figures_that_were_changed_later_says_so(store: Store) -> None:
    (note,) = explain_change(store, "MVM", "current_liabilities", [2023, 2024]).notes
    assert "2024" in note
    assert "1,828,944" in note
    (note,) = explain_change(store, "MVM", "current_liabilities", [2024, 2025]).notes
    assert "Current provisions" in note, "the change rests on lines of 2024 that were restated"


@pytest.mark.req("TL-5", "ING-5", "GR-4")
def test_restated_figure_inside_a_change_says_so(store: Store) -> None:
    text = cite(change(store, "MVM", "total_assets", 2024, 2025))
    assert "2024 restated, first published as 5,975,709" in text
    assert "restated" not in cite(change(store, "MVM", "total_assets", 2023, 2024))


@pytest.mark.req("TL-5", "ING-5")
def test_reasons_that_the_company_changed_later_are_named(store: Store) -> None:
    """The total is the same in both reports, but not the lines it is made of."""
    (note,) = explain_change(store, "MVM", "operating_cash_flow", [2023, 2024]).notes
    assert note.startswith("MVM later changed these lines for 2024: ")
    assert "Changes in other non-financial assets" in note
    assert "first published" in note
    (note,) = explain_change(store, "MVM", "operating_cash_flow", [2024, 2025]).notes
    assert "of its later report" in note


@pytest.mark.req("TL-4", "TL-5", "GR-6")
def test_missing_total_over_years_is_named_if_a_step_failed(changed: Any) -> None:
    broken = changed(
        "UPDATE facts SET status = 'failed' WHERE id = 'mol-2025/income_statement/0/2024'"
    )
    result = explain_change(broken, "MOL", "revenue", [2023, 2025])
    assert [c.year for c in result.changes] == ["2023 to 2024"]
    assert any("from 2023 to 2025 is not given" in note for note in result.notes)


@pytest.mark.req("TL-5")
def test_cash_is_explained_by_the_cash_flow_statement(store: Store) -> None:
    (note,) = explain_change(store, "MVM", "cash", [2024, 2025]).notes
    assert "cash flow statement" in note
    assert "No confirmed sum" not in note


@pytest.mark.req("TL-5")
def test_direction_is_written_by_code(store: Store) -> None:
    """The model does not see the values, and called a fall "revenue growth"."""
    assert "(Sales revenue, down from HUF" in cite(change(store, "MVM", "revenue", 2023, 2024))
    assert ", up from HUF" in cite(change(store, "MOL", "operating_cash_flow", 2024, 2025))
    assert "activities, from HUF" in cite(change(store, "MOL", "investing_cash_flow", 2024, 2025))


def test_two_lines_with_the_same_label_can_be_told_apart(store: Store) -> None:
    (text, *_) = notes([change(store, "MVM", "total_assets", 2024, 2025)])
    assert "Derivative financial assets (198,757 to 28,665) HUF -170,092 million" in text


def test_stray_comma_of_the_report_is_not_repeated(store: Store) -> None:
    found = change(store, "MVM", "operating_profit", 2023, 2024)
    assert found.new.amount == "HUF 557,359 million"


# Changes of ratios


@pytest.mark.req("TL-2", "TL-5")
@pytest.mark.parametrize(
    "case", BY_HAND["ratio_changes"], ids=lambda c: f"{c['company']}-{c['ratio']}-{c['to']}"
)
def test_change_of_a_ratio_as_calculated_by_hand(store: Store, case: dict[str, Any]) -> None:
    found = change(store, case["company"], case["ratio"], case["from"], case["to"])
    assert (shown(found.old), shown(found.new)) == (case["old"], case["new"])
    assert {fact.report for fact in inputs(found)} == {
        f"{case['company']} annual report {case['report']}"
    }
    if case["percent"]:
        assert f"{found.value / MILLION:,.0f}" == case["change"]
        assert found.share is not None
        assert f"{rounded(found.share * 100, 1)}%" == case["percent"]
        effects = sorted(f"{part.effect / MILLION:,.0f}" for part in found.parts)
        assert effects == sorted(case["parts"].values())
        assert sum(part.effect for part in found.parts) == found.value
    else:
        assert found.share is None
        assert found.parts == ()
        size = case["change"].removeprefix("-")
        points = f"{size} percentage points"
        assert found.amount == (points if case["old"].endswith("%") else size)
        assert found.label.startswith("Decrease" if case["change"].startswith("-") else "Increase")


@pytest.mark.req("TL-2", "TL-5")
def test_change_of_a_ratio_comes_with_formula_and_direction(store: Store) -> None:
    found = change(store, "MOL", "net_debt", 2024, 2025)
    assert found.label == "Decrease in net debt"
    assert cite(found).startswith(
        "HUF 144,570 million (17.6%) (net debt, down from HUF 819,394 million in 2024 to HUF"
        " 674,824 million in 2025, MOL annual report 2025, PDF page 199"
    )
    text = list(notes([found]))
    assert text[0] == "Net debt = long term debt + short term debt - cash."
    assert text[1].startswith("Effect of single lines on net debt of MOL, 2024 to 2025: ")


@pytest.mark.req("TL-4", "TL-5")
def test_change_of_a_ratio_never_uses_a_failed_figure(changed: Any) -> None:
    broken = changed("UPDATE facts SET status = 'failed' WHERE item = 'cash' AND year = 2024")
    result = explain_change(broken, "MOL", "net_debt", [2024, 2025])
    assert result.changes == []
    (error,) = result.errors
    assert "Cash and cash equivalents, 2024, did not pass its checks" in error


@pytest.mark.req("TL-4", "TL-5")
def test_total_over_years_never_uses_a_failed_figure(changed: Any) -> None:
    broken = changed("""
        INSERT INTO reports VALUES ('mol-2026', 'MOL', 2026, 'MOL annual report 2026', '', '', '');
        INSERT INTO facts SELECT * REPLACE ('mol-2026/income_statement/0/2025' AS id,
            'mol-2026' AS report_id, 1 AS value, 'failed' AS status)
        FROM facts WHERE id = 'mol-2025/income_statement/0/2025'
    """)
    found = explain_change(broken, "MOL", "revenue", [2023, 2025])
    assert all(fact.status != "failed" for one in found.changes for fact in inputs(one))
    assert inputs(found.changes[-1])[1].printed == "8,696,283"


@pytest.mark.req("TL-4", "TL-5")
def test_failed_line_is_not_shown_as_a_reason(changed: Any) -> None:
    broken = changed("""
        UPDATE facts SET status = 'failed' WHERE year = 2025 AND report_id = 'mol-2025'
            AND item = 'cash_flow_before_working_capital'
    """)
    result = explain_change(broken, "MOL", "operating_cash_flow", [2024, 2025])
    assert result.changes[0].parts == ()
    (note,) = result.notes
    assert "did not pass its checks" in note


@pytest.mark.req("TL-5")
def test_line_without_a_breakdown_says_so(store: Store) -> None:
    (note,) = explain_change(store, "MOL", "revenue", [2024, 2025]).notes
    assert note == "No confirmed sum in the statements shows the lines behind Net sales."
    assert explain_change(store, "MOL", "equity", [2024, 2025]).notes == []


@pytest.mark.req("TL-5")
def test_sum_written_both_ways_does_not_go_round_in_circles(changed: Any) -> None:
    both = changed("""
        INSERT INTO checks SELECT * REPLACE (id || 'b' AS id,
            [fact_ids[2], fact_ids[1], fact_ids[3]] AS fact_ids, [1, 1, -1] AS signs)
        FROM checks WHERE report_id = 'mol-2025'
            AND rule = 'Total assets = Total non-current assets + Total current assets';
        DELETE FROM checks WHERE rule LIKE 'Total non-current assets = %'
    """)
    parts = change(both, "MOL", "total_assets", 2024, 2025).parts
    assert "Total non-current assets" in {part.new.label for part in parts}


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
        "Effect of single lines on Profit from operation of MOL, 2024 to 2025, where a higher cost"
        " counts as negative: Raw materials and consumables used HUF +687,005 million; Net"
        " sales HUF -482,394 million;"
    )
    assert f"{len(found.parts) - 5} other lines together HUF " in moved


def test_a_single_line_left_over_is_named() -> None:
    found = change(Store(DATABASE), "MOL", "operating_profit", 2024, 2025)
    six = found.model_copy(update={"parts": found.parts[:6]})
    assert found.parts[5].new.label in next(iter(notes([six])))


def test_same_remark_on_two_lines_is_written_once(store: Store) -> None:
    text = list(notes([ratio(store, "MOL", "net_debt", 2025)]))
    assert "long term debt and short term debt (includes lease liabilities); cash (" in text[-1]


def test_old_value_of_zero_has_no_percentage(store: Store) -> None:
    found = change(store, "MOL", "revenue", 2024, 2025)
    zero = found.old.model_copy(update={"value": Decimal(0)})
    assert found.model_copy(update={"old": zero}).share is None


def test_sources_of_a_change_are_both_years(store: Store) -> None:
    assert [f.year for f in inputs(change(store, "MOL", "revenue", 2024, 2025))] == [2024, 2025]


@pytest.mark.req("TL-5")
def test_parts_come_only_from_sums_that_passed(changed: Any) -> None:
    broken = changed("UPDATE checks SET passed = false WHERE rule LIKE 'Profit from operation =%'")
    assert change(broken, "MOL", "operating_profit", 2024, 2025).parts == ()


@pytest.mark.req("TL-4", "TL-5")
@pytest.mark.parametrize("year", [2024, 2025])
def test_failed_figure_in_either_year_stops_the_change(changed: Any, year: int) -> None:
    broken = changed(f"UPDATE facts SET status = 'failed' WHERE item = 'revenue' AND year = {year}")
    result = explain_change(broken, "MOL", "revenue", [2024, 2025])
    assert (result.changes, len(result.errors)) == ([], 1)


def test_only_a_sum_with_costs_explains_their_sign(store: Store) -> None:
    (text, *_) = notes([change(store, "MVM", "current_liabilities", 2024, 2025)])
    assert "cost" not in text
    assert text.startswith("Effect of single lines on Current liabilities of MVM, 2024 to 2025: ")


@pytest.mark.req("TL-4", "TL-5")
@pytest.mark.parametrize("status", ["failed", "unchecked"])
def test_later_figure_that_cannot_be_used_is_mentioned(changed: Any, status: str) -> None:
    broken = changed(
        f"UPDATE facts SET status = '{status}' WHERE item = 'total_assets' AND year = 2024"
        " AND report_id = 'mvm-2025'"
    )
    result = explain_change(broken, "MVM", "total_assets", [2023, 2024])
    assert inputs(result.changes[0])[1].printed == "5,975,709"
    (note,) = result.notes
    assert note.startswith("The latest report is not used for the change from 2023 to 2024: ")
    assert "Total assets, 2024," in note


@pytest.mark.req("GR-4", "TL-5")
def test_restated_lines_behind_a_change_are_named(store: Store) -> None:
    """The change from 2024 to 2025 rests on lines of 2024 that MVM had changed."""
    found = explain_change(store, "MVM", "operating_profit", [2024, 2025])
    old = [part.old for change in found.changes for part in change.parts]
    assert any(fact.status == "restated" for fact in old)
    note = next(note for note in found.notes if "2024" in note)
    assert "Material-type expenses" in note
