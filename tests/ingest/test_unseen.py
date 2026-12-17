"""MOL's report for 2023, which was read for the first time after the program was finished.

It showed faults that the four reports of the app do not have. Nothing was written for it: the
company file is the one made from the reports for 2024 and 2025.
"""

from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path

import duckdb
import pytest

from evaluation.extraction import compare
from evaluation.xbrl import load_package, tagged_figures
from ingest.manifest import Report
from ingest.parse import ParsedFact, Statement
from ingest.run import Outcome, describe, ingest
from tests.ingest.saved import UNSEEN, SavedReader

DEPRECIATION = "Depreciation, depletion, amortisation and impairment"
PROVISIONS = "Increase/(decrease) in provisions"


class SwappedFigures(SavedReader):
    """The first parser puts the figures for 2022 of two neighbouring lines in the wrong order."""

    def statements(self, report: Report) -> list[Statement]:
        found = super().statements(report)
        place = {
            fact.label: fact
            for statement in found
            for fact in statement.facts
            if (fact.statement, fact.year) == ("cash_flow", 2022)
        }
        other = {
            place[DEPRECIATION].id: place[PROVISIONS],
            place[PROVISIONS].id: place[DEPRECIATION],
        }

        def swap(fact: ParsedFact) -> ParsedFact:
            source = other.get(fact.id, fact)
            return replace(fact, value=source.value, printed=source.printed)

        return [
            replace(statement, facts=tuple(swap(fact) for fact in statement.facts))
            for statement in found
        ]


def embed(texts: Sequence[str]) -> list[list[float]]:
    return [[1.0] + [0.0] * 1023 for _ in texts]


def read(path: Path, reader: SavedReader) -> tuple[Outcome, dict[str, str]]:
    """Run the ingestion, and return the status of each figure in the database."""
    outcome = ingest([UNSEEN], path, reader, embed, "test")
    with duckdb.connect(str(path), read_only=True) as db:
        return outcome, dict(db.execute("SELECT id, status FROM facts").fetchall())


def figures(outcome: Outcome) -> list[ParsedFact]:
    return [fact for statement in outcome.statements for fact in statement.facts]


@pytest.mark.req("ING-7", "EV-3")
def test_every_figure_is_the_one_the_company_tagged(tmp_path: Path) -> None:
    """Labels of earnings per share run over two lines. No sum covers them, so both readings had
    the same number of correct sums, and the one with the broken labels was kept."""
    outcome, _ = read(tmp_path / "new.duckdb", SavedReader())
    tagged = tagged_figures(load_package(UNSEEN.id, Path(__file__).with_name("unseen")))
    pairs = compare(figures(outcome), tagged)
    assert [pair for pair in pairs if pair.result != "right"] == []
    assert len(pairs) == 284
    kept = {choice.statement: choice.kept for choice in outcome.choices}
    assert kept["income_statement"] == "pdfplumber"


@pytest.mark.req("ING-6")
def test_statements_that_print_different_values_do_not_fail(tmp_path: Path) -> None:
    """Depreciation for 2022 is 475,533 on page 54 and 458,242 on page 58, where discontinued
    operations are included. Both are printed, and both fit the sums of their own statement."""
    outcome, status = read(tmp_path / "new.duckdb", SavedReader())
    assert [fact.label for fact in figures(outcome) if status[fact.id] == "failed"] == []
    printed = {
        fact.printed: status[fact.id]
        for fact in figures(outcome)
        if fact.label == DEPRECIATION and fact.year == 2022
    }
    assert printed == {"475,533": "validated", "458,242": "validated"}


@pytest.mark.req("ING-9")
def test_report_names_values_that_differ_between_statements(tmp_path: Path) -> None:
    outcome, _ = read(tmp_path / "new.duckdb", SavedReader())
    text = "\n".join(describe(outcome))
    part = text.split("## Printed differently in two statements")[1].split("\n## ")[0]
    assert "458,242 is printed, the parts give 475,533" in part
    assert "851,589 is printed, the parts give 851,590" in part


@pytest.mark.req("ING-5", "ING-13")
def test_swapped_figure_still_fails(tmp_path: Path) -> None:
    """The sums of the cash flow statement fit in any order of its lines. Only the comparison with
    the income statement shows the swap, so there the two parsers have to agree."""
    outcome, status = read(tmp_path / "new.duckdb", SwappedFigures())
    found = {
        fact.year: (fact.printed, status[fact.id])
        for fact in figures(outcome)
        if fact.statement == "cash_flow" and fact.label == DEPRECIATION
    }
    assert found == {2023: ("471,684", "validated"), 2022: ("31,816", "failed")}
