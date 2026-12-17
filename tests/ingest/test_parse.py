"""Every figure of a statement becomes a record that knows where it was printed.

The pages in tests/ingest/docling are Docling's real output, reduced to text and position.
"""

import json
from decimal import Decimal
from pathlib import Path

import pytest
import yaml

from ingest.normalise import UnreadableTable
from ingest.parse import ParsedFact, Statement, page_tables, read_statement, sample

pytestmark = pytest.mark.req("CO-3", "ING-2")

SAVED = Path(__file__).parent / "docling"
MILLION = 10**6


def statement(report: str, name: str, *pages: int, printed_offset: int = 0) -> Statement:
    tables = []
    for page in pages:
        saved = json.loads((SAVED / f"{report}-{page}.json").read_text(encoding="utf-8"))
        tables += page_tables(saved, range(page, page + 1))
    return read_statement(report, name, tables, printed_offset)


def find(parsed: Statement, label: str, year: int, occurrence: int = 1) -> ParsedFact:
    (fact,) = (
        fact
        for fact in parsed.facts
        if (fact.label, fact.year, fact.occurrence) == (label, year, occurrence)
    )
    return fact


def test_record_knows_value_unit_page_and_position() -> None:
    fact = find(statement("mol-2025", "balance_sheet", 199), "Property, plant and equipment", 2025)
    assert fact.id == "mol-2025/balance_sheet/0/2025"
    assert fact.value == Decimal("4361592") * MILLION
    assert (fact.printed, fact.currency, fact.scale) == ("4,361,592", "HUF", MILLION)
    assert (fact.page_pdf, fact.page_printed) == (199, 199)
    assert fact.box == (406.8, 165.5, 443.2, 174.5)  # left, top, right, bottom in points
    assert fact.parser == "docling"


def test_balance_sheet_is_the_one_entered_by_hand() -> None:
    seed = (Path(__file__).parent / "by_hand" / "mol-2025-balance-sheet.yaml").read_text(
        encoding="utf-8"
    )
    by_hand = [(row["label"], row["printed"]) for row in yaml.safe_load(seed)["rows"]]
    parsed = statement("mol-2025", "balance_sheet", 199)
    assert [(fact.label, fact.printed) for fact in parsed.facts if fact.year == 2025] == by_hand
    assert parsed.problems == ()


def test_earnings_per_share_keep_their_own_scale() -> None:
    parsed = statement("mol-2025", "income_statement", 197)
    assert {fact.scale for fact in parsed.facts} == {1, MILLION}
    assert all(fact.scale == 1 for fact in parsed.facts if "(HUF)" in fact.label)


def test_statement_over_two_pages() -> None:
    parsed = statement("mvm-2024", "balance_sheet", 8, 9, printed_offset=4)
    first, second = find(parsed, "Goodwill", 2024), find(parsed, "Share capital", 2024)
    assert (first.page_pdf, first.page_printed) == (8, 4)
    assert (second.page_pdf, second.page_printed) == (9, 5)
    assert second.row_no == 20, "rows are counted through the whole statement"
    assert len({fact.id for fact in parsed.facts}) == len(parsed.facts)


def test_label_that_occurs_twice() -> None:
    parsed = statement("mvm-2024", "balance_sheet", 8, 9, printed_offset=4)
    label = "Derivative financial assets"
    first, second = find(parsed, label, 2024, 1), find(parsed, label, 2024, 2)
    assert first.row_no < second.row_no
    assert first.value != second.value


def test_merged_rows_are_reported_and_left_out() -> None:
    parsed = statement("mvm-2024", "balance_sheet", 8, 9, printed_offset=4)
    assert len(parsed.problems) == 2
    assert all(problem.startswith("page 9: ") for problem in parsed.problems)
    assert not any(fact.label.endswith("Total equity and liabilities") for fact in parsed.facts)


def test_label_at_another_height_than_its_figures_is_reported() -> None:
    """Docling put the end of the second label into the first row. No figure looks wrong."""
    problems = statement("mol-2025", "cash_flow", 201).problems
    assert problems == (
        "page 201: 'discontinued operation' stands at another height than 482,821",
        "page 201: 'discontinued operation' stands at another height than 542,303",
    )


def test_pages_of_one_statement_must_agree() -> None:
    tables = []
    for name, page in (("mol-2025-199", 199), ("mvm-2024-9", 9)):
        saved = json.loads((SAVED / f"{name}.json").read_text(encoding="utf-8"))
        tables += page_tables(saved, [page])
    with pytest.raises(UnreadableTable, match="page 9: other years or another unit"):
        read_statement("x", "balance_sheet", tables, 0)


def test_page_without_a_table_is_an_error() -> None:
    saved = json.loads((SAVED / "mol-2025-199.json").read_text(encoding="utf-8"))
    with pytest.raises(UnreadableTable, match="page 200: expected one table, found 0"):
        page_tables(saved, range(199, 201))


def test_sample_is_random_but_repeatable() -> None:
    facts = statement("mol-2025", "balance_sheet", 199).facts
    assert sample(facts, 20, seed=1) == sample(facts, 20, seed=1)
    assert sample(facts, 20, seed=1) != sample(facts, 20, seed=2)
    assert len(set(sample(facts, 20, seed=1))) == 20
