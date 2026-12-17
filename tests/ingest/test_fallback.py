"""A table that Docling misread is read a second time, from the positions of the words."""

from collections.abc import Sequence
from dataclasses import replace

import pytest

from ingest.check import check_report, statuses
from ingest.fallback import Choice, Word, choose, disagreements, table_from_words
from ingest.parse import Box, ParsedFact, Statement
from tests.ingest.saved import DOCLING, REPORTS, again, company_of

pytestmark = pytest.mark.req("ING-7")

MISREAD = {
    "mol-2024": ["other_comprehensive_income"],
    "mol-2025": ["cash_flow"],
    "mvm-2024": ["balance_sheet"],
    "mvm-2025": ["balance_sheet"],
}
REGION = (0.0, 0.0, 600.0, 800.0)


def row(top: float, *cells: tuple[str, float, float]) -> list[Word]:
    return [Word(text, left, top, right, top + 9) for text, left, right in cells]


def texts(words: Sequence[Word], region: Box = REGION) -> list[list[str]]:
    return [[cell.text for cell in line] for line in table_from_words(1, words, region).grid]


def run(report_id: str) -> tuple[list[Statement], list[Choice]]:
    return choose(company_of(report_id), DOCLING[report_id], again(report_id))


def sums(report_id: str, statements: Sequence[Statement]) -> list[bool | None]:
    return [check.passed for check in check_report(company_of(report_id), statements)]


def find(statements: Sequence[Statement], name: str, label: str, year: int) -> ParsedFact:
    (fact,) = (
        fact
        for statement in statements
        for fact in statement.facts
        if (statement.name, fact.label, fact.year, fact.occurrence) == (name, label, year, 1)
    )
    return fact


# From words to a table

HEADER = [
    *row(10, ("Note", 370, 394), ("2025", 430, 456), ("2024", 490, 518)),
    *row(20, ("HUF million", 420, 456), ("HUF million", 480, 518)),
]


def test_words_become_cells_by_their_right_edge() -> None:
    words = [
        *HEADER,
        *row(30, ("Trade", 50, 70), ("payables", 72, 100), ("15.,", 380, 388), ("28.", 390, 396)),
        *row(30.8, ("1,234,567", 410, 456), ("-", 515, 518)),
    ]
    assert texts(words)[-1] == ["Trade payables", "15., 28.", "1,234,567", "-"]


def test_cell_knows_its_position() -> None:
    words = [*HEADER, *row(30, ("Trade", 50, 70), ("payables", 72, 100), ("5", 450, 456))]
    label, _, figure, _ = table_from_words(1, words, REGION).grid[-1]
    assert (label.box, figure.box) == ((50, 30, 100, 39), (450, 30, 456, 39))


def test_words_outside_the_table_are_left_out() -> None:
    words = [*HEADER, *row(30, ("Cash", 50, 70), ("5", 450, 456)), *row(790, ("7", 512, 517))]
    assert texts(words, (0, 0, 600, 60)) == texts(words[:-1])


def test_two_figures_in_one_place_stay_together() -> None:
    """The normaliser then refuses the cell. Choosing one of them would be a guess."""
    words = [*HEADER, *row(30, ("Cash", 50, 70), ("12", 430, 438), ("5", 452, 456))]
    assert texts(words)[-1][2] == "12 5"


# The real pages


@pytest.mark.parametrize("report_id", REPORTS)
def test_misread_tables_are_replaced_by_the_better_version(report_id: str) -> None:
    statements, choices = run(report_id)
    assert [choice.statement for choice in choices] == MISREAD[report_id], "only these are tried"
    assert all(choice.kept == "pdfplumber" for choice in choices)
    assert all((choice.second or 0) > choice.first for choice in choices), "more sums are right"
    for statement in statements:
        parser = "pdfplumber" if statement.name in MISREAD[report_id] else "docling"
        assert {fact.parser for fact in statement.facts} == {parser}
        assert not statement.problems
        assert not statement.doubtful
    assert all(passed is True for passed in sums(report_id, statements))


def test_all_figures_are_there_after_the_second_reading() -> None:
    statements = {report_id: run(report_id)[0] for report_id in REPORTS}
    assert sum(len(s.facts) for found in statements.values() for s in found) == 1160

    mvm, mol = statements["mvm-2024"], statements["mol-2025"]
    assert find(mvm, "balance_sheet", "Liabilities", 2024).printed == "3,806,355"
    assert find(mvm, "balance_sheet", "Total equity and liabilities", 2023).printed == "7,025,452"
    label = "Profit/(Loss) before tax from continuing operation"
    assert find(mol, "cash_flow", label, 2025).printed == "482,821", "the label found by eye"
    place = ("other_comprehensive_income", "Profit/(Loss) for the year", 2024)
    profit = find(statements["mol-2024"], *place)
    assert profit.printed == "355,810"


def test_page_and_position_survive_the_second_reading() -> None:
    second = again("mvm-2024")["balance_sheet"]
    first = DOCLING["mvm-2024"][1]
    label = "Trade payables and other non-derivative financial liabilities"
    new, old = (find([s], "balance_sheet", label, 2024) for s in (second, first))
    assert (new.page_pdf, new.page_printed) == (old.page_pdf, old.page_printed)
    assert new.value == old.value
    assert new.box and old.box
    assert all(abs(a - b) < 5 for a, b in zip(new.box, old.box, strict=True))


# The choice


def without_first_figure(statement: Statement) -> Statement:
    return replace(statement, facts=statement.facts[1:])


def test_tie_keeps_the_first_version() -> None:
    report_id = "mol-2025"
    first = DOCLING[report_id]
    (cash_flow,) = (s for s in first if s.name == "cash_flow")
    facts = tuple(replace(fact, parser="pdfplumber") for fact in cash_flow.facts)
    statements, (choice,) = choose(
        company_of(report_id), first, {"cash_flow": replace(cash_flow, facts=facts)}
    )
    assert (choice.kept, choice.first) == ("docling", choice.second)
    assert statements == first


def test_what_still_fails_stays_failed() -> None:
    """The second version is worse, or there is none."""
    report_id = "mol-2025"
    first = DOCLING[report_id]
    (cash_flow,) = (s for s in first if s.name == "cash_flow")
    for second in ({}, {"cash_flow": replace(cash_flow, facts=cash_flow.facts[:20])}):
        statements, (choice,) = choose(company_of(report_id), first, second)
        assert choice.kept == "docling"
        status = statuses(cash_flow.facts, check_report(company_of(report_id), statements))
        assert status[cash_flow.facts[0].id] == "failed"


def test_good_table_is_not_replaced() -> None:
    first = DOCLING["mvm-2025"]
    second = again("mvm-2025")
    second["cash_flow"] = without_first_figure(second["cash_flow"])
    statements, choices = choose(company_of("mvm-2025"), first, second)
    assert [choice.statement for choice in choices] == ["balance_sheet"]
    assert {s.facts[0].parser for s in statements if s.name == "cash_flow"} == {"docling"}


# Two readings of every table


@pytest.mark.req("ING-13")
@pytest.mark.parametrize("report_id", REPORTS)
def test_both_parsers_agree_on_every_table_that_passed(report_id: str) -> None:
    second = again(report_id)
    for statement in DOCLING[report_id]:
        found = disagreements(statement, second[statement.name])
        assert bool(found) == (statement.name in MISREAD[report_id]), found


@pytest.mark.req("ING-13")
def test_swapped_labels_are_noticed_although_the_sums_fit() -> None:
    second = again("mol-2025")["balance_sheet"]
    (first,) = (s for s in DOCLING["mol-2025"] if s.name == "balance_sheet")
    names = {"Securities": "Income tax receivable", "Income tax receivable": "Securities"}
    swapped = replace(
        first, facts=tuple(replace(f, label=names.get(f.label, f.label)) for f in first.facts)
    )
    others = [s for s in DOCLING["mol-2025"] if s.name != "balance_sheet"]
    checks = check_report(company_of("mol-2025"), [*others, swapped])
    assert all(check.passed for check in checks if check.statement == "balance_sheet")
    found = disagreements(swapped, second)
    assert len(found) == 4
    assert "Securities, 2025: 9,926 or 168,758" in found
