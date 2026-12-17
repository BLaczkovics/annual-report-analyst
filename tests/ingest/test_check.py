"""Figures are checked by sums, and each gets a status that can be explained.

The small statements at the top show one rule at a time. Below them, the rules of both companies
run on Docling's real output for all four reports.
"""

import json
from collections import Counter
from dataclasses import replace
from decimal import Decimal
from pathlib import Path

import pytest
from pydantic import ValidationError

from ingest.check import (
    Check,
    Company,
    Rule,
    check_report,
    compare_reports,
    find_differences,
    find_items,
    load_company,
    show,
    status_of,
)
from ingest.manifest import load
from ingest.parse import ParsedFact, Statement, page_tables, read_statement

SAVED = Path(__file__).parent / "docling"
MILLION = 10**6
REPORTS = ["mol-2024", "mol-2025", "mvm-2024", "mvm-2025"]


def small(name: str, *rows: tuple[str, int], year: int = 2025) -> Statement:
    """A statement with one year, in millions."""
    seen: Counter[str] = Counter()
    facts = []
    for row_no, (label, number) in enumerate(rows):
        seen[label] += 1
        facts.append(
            ParsedFact(
                report="x", statement=name, row_no=row_no, label=label, occurrence=seen[label],
                year=year, value=Decimal(number) * MILLION, printed=f"{number:,}", currency="HUF",
                scale=MILLION, marks="", page_pdf=1, page_printed=1, box=None, parser="test",
            )
        )  # fmt: skip
    return Statement("x", name, tuple(facts), (), ())


def run(rule: dict[str, object], *statements: Statement) -> Check:
    """Apply one rule to the first statement."""
    company = Company.model_validate(
        {"company": "X", "items": {}, "checks": {statements[0].name: [rule]}}
    )
    (check,) = check_report(company, statements)
    return check


def saved(report_id: str) -> list[Statement]:
    """The statements of a real report, from Docling's saved output."""
    report = next(report for report in load().reports if report.id == report_id)
    result = []
    for name, place in report.statements.items():
        tables = []
        for page in range(place.pages[0], place.pages[1] + 1):
            text = (SAVED / f"{report_id}-{page}.json").read_text(encoding="utf-8")
            tables += page_tables(json.loads(text), [page])
        result.append(read_statement(report_id, name, tables, place.printed_offset))
    return result


STATEMENTS = {report_id: saved(report_id) for report_id in REPORTS}


def company_of(report_id: str) -> Company:
    return load_company(report_id.split("-")[0].upper())


def checks_of(*report_ids: str) -> list[Check]:
    return [
        check
        for report_id in report_ids
        for check in check_report(company_of(report_id), STATEMENTS[report_id])
    ]


def find(report_id: str, statement: str, label: str, year: int, occurrence: int = 1) -> ParsedFact:
    (fact,) = (
        fact
        for parsed in STATEMENTS[report_id]
        for fact in parsed.facts
        if (parsed.name, fact.label, fact.year, fact.occurrence)
        == (statement, label, year, occurrence)
    )
    return fact


def change(statements: list[Statement], fact: ParsedFact, value: Decimal) -> list[Statement]:
    """The same statements with another value for one figure."""
    changed = replace(fact, value=value)
    return [
        replace(s, facts=tuple(changed if f.id == fact.id else f for f in s.facts))
        for s in statements
    ]


# One rule at a time

ASSETS = [("Cash", 10), ("Stocks", 20), ("Current assets", 30)]
COSTS = [("Costs", 25), ("Material", 20), ("of which energy", 9), ("Staff", 5), ("Profit", 8)]


@pytest.mark.req("ING-5")
@pytest.mark.parametrize(
    ("rule", "rows"),
    [
        ({"total": "Current assets", "parts": ["Cash", "Stocks"]}, ASSETS),
        ({"total": "Current assets", "first": "Cash"}, ASSETS),
        (
            {
                "total": "Costs",
                "first": "Material",
                "last": "Staff",
                "without": ["of which energy"],
            },
            COSTS,
        ),
        (
            {"total": "Profit", "parts": ["Sales"], "minus": ["Costs"]},
            [("Sales", 33), ("Costs", 25), ("Profit", 8)],
        ),
        (
            {"total": "Total", "parts": ["Derivatives", "Derivatives (2nd)"]},
            [("Derivatives", 1), ("Derivatives", 2), ("Total", 3)],
        ),
    ],
    ids=["named parts", "range above the total", "total above its parts", "subtracted", "repeated"],
)
def test_rule_passes_and_fails(rule: dict[str, object], rows: list[tuple[str, int]]) -> None:
    check = run(rule, small("balance_sheet", *rows))
    assert check.passed is True

    total = next(n for n, (label, _) in enumerate(rows) if label == rule["total"])
    rows = [(label, number + (n == total)) for n, (label, number) in enumerate(rows)]
    check = run(rule, small("balance_sheet", *rows))
    assert check.passed is False
    assert check.difference == MILLION


@pytest.mark.req("ING-5")
def test_rule_across_two_statements() -> None:
    rule: dict[str, object] = {"total": "Closing cash", "parts": [{"balance_sheet": "Cash"}]}
    cash_flow = small("cash_flow", ("Closing cash", 10))
    assert run(rule, cash_flow, small("balance_sheet", ("Cash", 10))).passed is True
    assert run(rule, cash_flow, small("balance_sheet", ("Cash", 11))).passed is False


@pytest.mark.req("ING-6")
def test_rule_names_its_lines_and_figures() -> None:
    rule: dict[str, object] = {"total": "Profit", "parts": ["Sales"], "minus": ["Costs"]}
    check = run(rule, small("income_statement", ("Sales", 33), ("Costs", 25), ("Profit", 8)))
    assert check.rule == "Profit = Sales \N{MINUS SIGN} Costs"
    assert check.fact_ids == tuple(f"x/income_statement/{n}/2025" for n in (2, 0, 1))


@pytest.mark.req("ING-5")
def test_rule_with_a_missing_line_says_nothing_about_the_others() -> None:
    rule: dict[str, object] = {"total": "Current assets", "parts": ["Cash", "Stocks"]}
    statement = small("balance_sheet", ("Cash", 10), ("Current assets", 30))
    check = run(rule, statement)
    assert check.passed is None
    assert check.missing == ("Stocks",)
    assert status_of(statement.facts[0], [check]) == "unchecked"


@pytest.mark.req("ING-5")
@pytest.mark.parametrize(
    "rule",
    [
        {"total": "A"},
        {"total": "A", "first": "B", "parts": ["C"]},
        {"total": "A", "parts": ["B"], "last": "C"},
        {"total": "A", "parts": ["B"], "without": ["C"]},
    ],
)
def test_unclear_rule_is_rejected(rule: dict[str, object]) -> None:
    with pytest.raises(ValidationError, match="either"):
        Rule.model_validate(rule)


@pytest.mark.req("ING-12")
def test_figure_with_digits_cut_off_is_named() -> None:
    rule: dict[str, object] = {"total": "Total", "first": "A"}
    check = run(rule, small("balance_sheet", ("A", 557359), ("B", 200), ("Total", 1557800)))
    assert check.passed is False
    assert check.hints == (), "no figure can be completed to fit"

    check = run(rule, small("balance_sheet", ("A", 1557), ("B", 200), ("Total", 1557800)))
    assert check.hints == ("A: 1,557 would fit as 1,557,600",)


@pytest.mark.req("ING-12")
def test_hint_works_for_subtracted_and_negative_figures() -> None:
    rule: dict[str, object] = {"total": "Profit", "parts": ["Sales"], "minus": ["Costs"]}
    check = run(rule, small("income_statement", ("Sales", 5000), ("Costs", 12), ("Profit", 3766)))
    assert check.hints == ("Costs: 12 would fit as 1,234",)

    check = run(rule, small("income_statement", ("Sales", 10), ("Costs", 1510), ("Profit", -15)))
    assert check.hints == ("Profit: -15 would fit as -1,500",)


# The rules of both companies on the real reports


@pytest.mark.req("ING-5")
@pytest.mark.parametrize("report_id", REPORTS)
def test_real_failures_are_the_known_ones(report_id: str) -> None:
    """Docling gave some figures the label of another line. No sum is wrong."""
    failed = [check for check in checks_of(report_id) if check.passed is False]
    in_doubt = {"mol-2024": ["other_comprehensive_income"], "mol-2025": ["cash_flow"]}
    assert [check.statement for check in failed] == in_doubt.get(report_id, [])
    assert all(check.rule == "Labels stand beside their figures" for check in failed)


@pytest.mark.req("ING-6")
def test_line_in_doubt_is_no_evidence_against_others() -> None:
    """Page 52 gives a wrong profit for 2024. The income statement has the right one."""
    checks = checks_of("mol-2024")
    profit = "PROFIT / (LOSS) FOR THE PERIOD"
    total = "Total comprehensive income for the period"
    for statement, label in (("income_statement", profit), ("other_comprehensive_income", total)):
        assert status_of(find("mol-2024", statement, label, 2024), checks) == "validated"


@pytest.mark.req("ING-5")
def test_every_line_named_in_a_rule_exists() -> None:
    """A typing error in a company file would make a rule impossible instead of wrong."""
    missing = {
        (check.statement, check.year, label)
        for report_id in ("mvm-2024", "mvm-2025", "mol-2024", "mol-2025")
        for check in checks_of(report_id)
        for label in check.missing
    }
    merged = {"Liabilities", "Total equity and liabilities"}  # on MVM's page 9, in both reports
    assert {label for name, _, label in missing if name == "balance_sheet"} == merged
    assert {label for name, _, label in missing if name != "balance_sheet"} == {
        "Profit/(Loss) for the year",
        "Profit/(Loss) for the year from discontinued operations",
        "Profit/(Loss) before tax from continuing operation",
    }


@pytest.mark.req("ING-5")
def test_one_unit_more_fails_for_every_validated_figure() -> None:
    """The tolerance is zero: a misread last digit never passes."""
    for report_id, statements in STATEMENTS.items():
        company = company_of(report_id)
        checks = check_report(company, statements)
        for statement in statements:
            for fact in statement.facts:
                if status_of(fact, checks) != "validated":
                    continue
                changed = change(statements, fact, fact.value + fact.scale)
                assert status_of(fact, check_report(company, changed)) == "failed", fact.id


@pytest.mark.req("ING-5")
def test_each_company_has_its_own_cash_rule() -> None:
    def rules(report_id: str) -> list[str]:
        checks = check_report(company_of(report_id), STATEMENTS[report_id])
        place = ("cash_flow", 2025, True)
        return [c.rule for c in checks if (c.statement, c.year, c.passed) == place]

    mol, mvm = rules("mol-2025"), rules("mvm-2025")
    closing = "Cash and cash equivalents at the end of the year"
    assert any(rule.startswith("Increase") and "Currency translation" in rule for rule in mol)
    assert f"{closing} = Cash and cash equivalents (balance sheet)" in mol
    assert any(rule.startswith(closing) and "exchange rates" in rule for rule in mvm)
    assert not any("(balance sheet)" in rule for rule in mvm)


@pytest.mark.req("ING-6")
def test_earnings_per_share_stay_unchecked() -> None:
    checks = check_report(company_of("mol-2025"), STATEMENTS["mol-2025"])
    label = "Basic earnings per share attributable to owners of the parent (HUF)"
    assert status_of(find("mol-2025", "income_statement", label, 2025), checks) == "unchecked"


@pytest.mark.req("ING-6")
def test_wrong_label_fails_although_the_sums_fit() -> None:
    """Page 201: the figure is right, but its label has the end of the next one."""
    checks = check_report(company_of("mol-2025"), STATEMENTS["mol-2025"])
    (cash_flow,) = (s for s in STATEMENTS["mol-2025"] if s.name == "cash_flow")
    rows = {fact.row_no: status_of(fact, checks) for fact in cash_flow.facts if fact.year == 2025}
    assert (rows[0], rows[1]) == ("failed", "failed"), "the next line lost the end of its label"
    assert rows[2] == "validated"


@pytest.mark.req("ING-5", "ING-6")
def test_changed_total_assets_become_restated() -> None:
    company = load_company("MVM")
    differences = compare_reports(company, STATEMENTS["mvm-2024"], STATEMENTS["mvm-2025"])
    old = find("mvm-2024", "balance_sheet", "Total assets", 2024)
    new = find("mvm-2025", "balance_sheet", "Total assets", 2024)
    assert (old.printed, new.printed) == ("5,975,709", "5,704,646")
    assert (old.id, new.id) in {(d.earlier.id, d.later.id) for d in differences}

    checks = checks_of("mvm-2024", "mvm-2025")
    for fact in (old, new):
        assert status_of(fact, checks, differences) == "restated"
        assert status_of(fact, checks) == "validated"


@pytest.mark.req("ING-5", "ING-6")
def test_misread_figure_does_not_make_the_right_one_restated() -> None:
    """On page 52 a figure has the wrong label. MOL has not changed anything."""
    company = load_company("MOL")
    differences = compare_reports(company, STATEMENTS["mol-2024"], STATEMENTS["mol-2025"])
    checks = checks_of("mol-2024", "mol-2025")
    place = ("other_comprehensive_income", "Profit/(Loss) for the year", 2024)
    misread, right = find("mol-2024", *place), find("mol-2025", *place)
    assert (misread.printed, right.printed) == ("(40,893)", "355,810")
    assert (misread.id, right.id) in {(d.earlier.id, d.later.id) for d in differences}
    assert status_of(misread, checks, differences) == "failed"
    assert status_of(right, checks, differences) == "validated"


@pytest.mark.req("ING-5")
def test_difference_does_not_hide_a_failed_check() -> None:
    company = load_company("MVM")
    old = find("mvm-2024", "balance_sheet", "Total assets", 2024)
    wrong = change(STATEMENTS["mvm-2024"], old, old.value + old.scale)
    differences = compare_reports(company, wrong, STATEMENTS["mvm-2025"])
    fact = next(f for s in wrong for f in s.facts if f.id == old.id)
    assert status_of(fact, check_report(company, wrong), differences) == "failed"


@pytest.mark.req("ING-5")
def test_changed_wording_is_still_the_same_line() -> None:
    """'Loss on hedges' in one report is 'Gain on hedges' in the next. The figure did not change."""
    company = load_company("MVM")
    checks = check_report(company, STATEMENTS["mvm-2025"])
    label = "Gain on hedges of a net investment in a foreign operation"
    fact = find("mvm-2025", "comprehensive_income", label, 2024)
    assert status_of(fact, checks) == "validated"
    differences = compare_reports(company, STATEMENTS["mvm-2024"], STATEMENTS["mvm-2025"])
    assert fact.id not in {d.later.id for d in differences}


@pytest.mark.req("ING-5")
def test_mol_changed_nothing() -> None:
    differences = compare_reports(
        load_company("MOL"), STATEMENTS["mol-2024"], STATEMENTS["mol-2025"]
    )
    assert {d.earlier.statement for d in differences} <= {"other_comprehensive_income"}, (
        "only the page that was read wrongly"
    )


@pytest.mark.req("ING-4")
@pytest.mark.parametrize("report_id", REPORTS)
def test_named_lines_are_found(report_id: str) -> None:
    items, missing = find_items(company_of(report_id), STATEMENTS[report_id])
    unreadable = {"total_liabilities"} if report_id.startswith("mvm") else set()
    assert set(missing) == unreadable, "MVM's line is merged with another one on page 9"
    total = next(f for s in STATEMENTS[report_id] for f in s.facts if f.label == "Total assets")
    assert items[total.id] == "total_assets"


@pytest.mark.req("ING-4")
def test_both_companies_name_the_same_lines() -> None:
    names = [
        {item for lines in load_company(company).items.values() for item in lines}
        for company in ("MOL", "MVM")
    ]
    assert names[0] == names[1]


@pytest.mark.req("ING-6", "ING-12")
def test_result_can_be_read_by_a_person() -> None:
    statements = [s for report_id in REPORTS for s in STATEMENTS[report_id]]
    differences = find_differences(load().reports, statements)
    text = "\n".join(show(statements, checks_of(*REPORTS), differences, with_rules=True))
    assert "| mvm-2024, Total assets | 2024 | 5,975,709 | 5,704,646 | restated, restated |" in text
    assert "label in doubt: Profit/(Loss) before tax from continuing operation disc" in text
    rule = "Total assets = Total non-current assets + Total current assets"
    assert f"- mol-2025, 2025: {rule}" in text
    assert "Liabilities: cannot be checked, missing: Liabilities" in text
