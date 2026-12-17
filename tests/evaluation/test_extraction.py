"""Our figures against the ones the companies tagged themselves. The value never makes a pair."""

from collections import Counter
from dataclasses import replace
from decimal import Decimal
from pathlib import Path

import duckdb
import pytest

from evaluation.extraction import Pair, compare, table
from evaluation.xbrl import Cell, Package, Row, Tagged, load_package, tagged_figures
from ingest.database import read_statements
from ingest.parse import ParsedFact
from tests.ingest.saved import DOCLING, REPORTS

DATABASE = Path(__file__).parents[2] / "data" / "analyst.duckdb"
MILLION = 10**6


def ours(label: str, value: int, year: int = 2025, occurrence: int = 1) -> ParsedFact:
    return ParsedFact(
        report="mol-2025", statement="balance_sheet", row_no=0, label=label, occurrence=occurrence,
        year=year, value=Decimal(value) * MILLION, printed=f"{value:,}", currency="HUF",
        scale=MILLION, marks="", page_pdf=199, page_printed=199, box=None, parser="docling",
    )  # fmt: skip


def theirs(label: str, value: int, year: int = 2025, occurrence: int = 1) -> Tagged:
    return Tagged(
        "balance_sheet", label, occurrence, year, Decimal(value) * MILLION, "ifrs-full:X", year
    )


def results(facts: list[ParsedFact], tagged: list[Tagged]) -> list[str]:
    return [pair.result for pair in compare(facts, tagged)]


@pytest.mark.req("EV-2")
def test_swapped_labels_are_two_errors_although_both_values_are_there() -> None:
    facts = [ours("Inventories", 780), ours("Securities", 168)]
    assert results(facts, [theirs("Inventories", 168), theirs("Securities", 780)]) == ["wrong"] * 2


@pytest.mark.req("EV-2")
def test_same_value_under_another_label_is_missing_and_left_over() -> None:
    pairs = compare([ours("Inventory", 780)], [theirs("Inventories", 780)])
    assert [(pair.result, pair.ours is None) for pair in pairs] == [
        ("missing", True),
        ("not tagged", False),
    ]


@pytest.mark.req("EV-2")
def test_repeated_labels_pair_by_their_order() -> None:
    label = "Derivative financial assets"
    facts = [ours(label, 5, occurrence=1), ours(label, 9, occurrence=2)]
    tagged = [theirs(label, 5, occurrence=1), theirs(label, 9, occurrence=2)]
    assert results(facts, tagged) == ["right", "right"]
    assert results(facts, [tagged[0]]) == ["right", "not tagged"]


@pytest.mark.req("EV-2")
def test_spaces_case_dashes_and_stars_do_not_matter_but_words_do() -> None:
    one = [theirs("Equity-accounted investees \N{EN DASH} share of OCI *", 5)]
    assert results([ours("Equity-accounted  investees - Share of OCI", 5)], one) == ["right"]
    assert results([ours("Equity-accounted investees", 5)], one) == ["missing", "not tagged"]


@pytest.mark.req("EV-3")
@pytest.mark.parametrize(
    ("value", "result"),
    [
        (780, "right"),
        (-780, "sign"),
        (780_000, "scale"),
        (781, "wrong"),
        (78, "wrong"),
        (0, "wrong"),
    ],
)
def test_planted_errors_are_named_and_never_missing(value: int, result: str) -> None:
    assert results([ours("Inventories", value)], [theirs("Inventories", 780)]) == [result]


def cell(column: int, printed: str, value: int, year: int, concept: str = "ifrs-full:X") -> Cell:
    return Cell(column, printed, Decimal(value), concept, year, ("sheet",), False)


def package(*rows: Row) -> Package:
    return Package({"sheet": ("ifrs-full:Assets",)}, rows)


@pytest.mark.req("EV-3")
def test_printed_negative_and_tagged_positive_is_no_sign_error() -> None:
    """Dividends paid: the tag means a payment, so its value is positive."""
    for printed in ("(102,000)", "-102,000", "\N{MINUS SIGN}102,000"):
        (figure,) = tagged_figures(package(Row(1, "Dividends", (cell(2, printed, 102_000, 2025),))))
        assert figure.value == -102_000


@pytest.mark.req("EV-2")
def test_opening_balance_belongs_to_the_year_of_its_column() -> None:
    rows = (
        Row(1, "Assets", (cell(2, "9", 9, 2025), cell(3, "8", 8, 2024))),
        Row(1, "Net change", (cell(2, "2", 2, 2025), cell(3, "1", 1, 2024))),
        Row(1, "Opening", (cell(2, "7", 7, 2024), cell(3, "6", 6, 2023))),
    )
    found = {
        (f.label, f.year): (int(f.value), f.tagged_year) for f in tagged_figures(package(*rows))
    }
    assert found["Opening", 2025] == (7, 2024)
    assert found["Opening", 2024] == (6, 2023)


@pytest.mark.req("EV-1")
def test_tables_outside_the_four_statements_are_left_out() -> None:
    equity = replace(cell(2, "5", 5, 2025), with_dimension=True)
    rows = (
        Row(1, "Total assets", (cell(2, "9", 9, 2025),)),
        Row(2, "Closing balance", (equity, cell(3, "9", 9, 2025))),
        Row(None, "", (cell(0, "275", 275, 2025),)),
    )
    assert [figure.label for figure in tagged_figures(package(*rows))] == ["Total assets"]


@pytest.mark.req("EV-1")
def test_unknown_statement_is_an_error() -> None:
    unknown = Package({"sheet": ()}, (Row(1, "Total assets", (cell(2, "9", 9, 2025),)),))
    with pytest.raises(ValueError, match="which statement"):
        tagged_figures(unknown)


# The real figures


def real(report: str, facts: list[ParsedFact]) -> list[Pair]:
    return compare(facts, tagged_figures(load_package(report)))


def from_database(report: str) -> list[ParsedFact]:
    with duckdb.connect(str(DATABASE), read_only=True) as db:
        return [fact for s in read_statements(db) if s.report == report for fact in s.facts]


@pytest.mark.req("EV-1", "EV-3")
def test_every_figure_the_app_uses_is_the_one_the_company_tagged() -> None:
    counts = {}
    for report in REPORTS:
        pairs = real(report, from_database(report))
        assert [pair for pair in pairs if pair.result != "right"] == []
        counts[report] = len(pairs)
    assert counts == {"mol-2024": 284, "mol-2025": 284, "mvm-2024": 294, "mvm-2025": 298}


@pytest.mark.req("EV-3")
def test_errors_of_the_first_parser_are_found() -> None:
    """The comparison sees exactly what the second parser repaired."""
    found = Counter(
        pair.result
        for report in REPORTS
        for pair in real(report, [fact for s in DOCLING[report] for fact in s.facts])
    )
    assert found == {"right": 1145, "wrong": 1, "missing": 14, "not tagged": 6}


@pytest.mark.req("EV-3")
def test_table_has_a_line_for_each_statement_and_company() -> None:
    facts = [ours("Inventories", 780), ours("Securities", 1)]
    pairs = compare(facts, [theirs("Inventories", 780), theirs("Cash", 5)])
    text = "\n".join(table({"mol-2025": pairs}))
    assert "| mol-2025 | balance sheet | 2 | 50.0% | 1 | 100.0% | 0 | 0 | 0 | 1 | 1 |" in text
    assert "| **MOL** | " in text
