"""Read the statements named in the manifest, and turn every figure into a record of its origin.

    python -m ingest.parse                        all reports: figures and problems per statement
    python -m ingest.parse mol-2025 --sample 20   20 figures chosen at random, to check by eye

Docling finds the tables, `normalise` reads the cells. This module adds where each figure stands,
and uses the positions to find labels that Docling put into the wrong row.
"""

import argparse
import random
import sys
import time
from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Any

from ingest.manifest import Report, load
from ingest.normalise import Table, UnreadableTable, read_table

# Share of its height that a label has in common with its figures. On the 18 pages it is at least
# 0.52 where the label is right, and at most 0.24 where it belongs to another row.
SAME_LINE = 0.4

Box = tuple[float, float, float, float]  # left, top, right, bottom in points from the top left


@dataclass(frozen=True)
class Cell:
    text: str
    box: Box | None  # None for an empty cell


@dataclass(frozen=True)
class PageTable:
    page: int
    grid: tuple[tuple[Cell, ...], ...]


@dataclass(frozen=True)
class ParsedFact:
    report: str
    statement: str
    row_no: int  # counted through the whole statement, from 0
    label: str  # as printed, without the star of a footnote
    occurrence: int  # 1 for the first row with this label
    year: int
    value: Decimal  # in full units
    printed: str
    currency: str
    scale: int
    marks: str
    page_pdf: int
    page_printed: int
    box: Box | None
    parser: str

    @property
    def id(self) -> str:
        return f"{self.report}/{self.statement}/{self.row_no}/{self.year}"


@dataclass(frozen=True)
class Statement:
    report: str
    name: str
    facts: tuple[ParsedFact, ...]
    problems: tuple[str, ...]
    doubtful: tuple[str, ...] = ()  # ids of figures whose label may belong to another row
    regions: tuple[tuple[int, Box], ...] = ()  # where the table stands, for each page
    printed_offset: int = 0


def read_statement(
    report: str,
    name: str,
    tables: Sequence[PageTable],
    printed_offset: int,
    parser: str = "docling",
) -> Statement:
    """Join the pages of one statement. Each page has its own header, and they must agree."""
    facts: list[ParsedFact] = []
    problems: list[str] = []
    doubtful: list[str] = []
    seen: Counter[str] = Counter()
    row_no = 0
    header = None
    for page in tables:
        table = read_table([[cell.text for cell in row] for row in page.grid])
        if header not in (None, (table.years, table.unit)):
            raise UnreadableTable(f"page {page.page}: other years or another unit than before")
        header = (table.years, table.unit)
        misplaced, rows = _misplaced_labels(page, table)
        problems += [f"page {page.page}: {problem}" for problem in (*misplaced, *table.problems)]
        for number, row in enumerate(table.rows):
            seen[row.label] += 1
            for figure in row.figures:
                line, column = figure.cell
                fact = ParsedFact(
                    report=report,
                    statement=name,
                    row_no=row_no,
                    label=row.label,
                    occurrence=seen[row.label],
                    year=figure.year,
                    value=figure.value,
                    printed=figure.printed,
                    currency=figure.unit.currency,
                    scale=figure.unit.scale,
                    marks=row.marks + figure.marks,
                    page_pdf=page.page,
                    page_printed=page.page - printed_offset,
                    box=page.grid[line][column].box,
                    parser=parser,
                )
                facts.append(fact)
                if number in rows or not row.label:
                    doubtful.append(fact.id)
            row_no += 1
    regions = tuple((page.page, _region(page)) for page in tables)
    return Statement(
        report, name, tuple(facts), tuple(problems), tuple(doubtful), regions, printed_offset
    )


def _region(page: PageTable) -> Box:
    boxes = [cell.box for row in page.grid for cell in row if cell.box]
    if not boxes:
        raise UnreadableTable(f"page {page.page}: the table has no positions")
    lefts, tops, rights, bottoms = zip(*boxes, strict=True)
    return min(lefts), min(tops), max(rights), max(bottoms)


def _misplaced_labels(page: PageTable, table: Table) -> tuple[list[str], set[int]]:
    """Compare heights on the page. Docling can put a line of one label into the row above.

    Also returns the rows in doubt: the one with the wrong line, and its neighbours, because one
    of them has lost that line.
    """
    problems = []
    rows: set[int] = set()
    for number, row in enumerate(table.rows):
        for figure in row.figures:
            line, column = figure.cell
            label, printed = page.grid[line][0], page.grid[line][column]
            if label.box and printed.box and _shared_height(label.box, printed.box) < SAME_LINE:
                problems.append(f"{label.text!r} stands at another height than {figure.printed}")
                rows |= {number - 1, number, number + 1}
    return problems, rows


def _shared_height(one: Box, other: Box) -> float:
    shared = min(one[3], other[3]) - max(one[1], other[1])
    return shared / min(one[3] - one[1], other[3] - other[1])


def page_tables(document: dict[str, Any], pages: Iterable[int]) -> list[PageTable]:
    """Take the one table of each page from Docling's exported document."""
    result = []
    for page in pages:
        tables = [table for table in document["tables"] if table["prov"][0]["page_no"] == page]
        if len(tables) != 1:
            raise UnreadableTable(f"page {page}: expected one table, found {len(tables)}")
        grid = tuple(tuple(_cell(cell) for cell in row) for row in tables[0]["data"]["grid"])
        result.append(PageTable(page, grid))
    return result


def _cell(cell: dict[str, Any]) -> Cell:
    box = cell.get("bbox")
    if not box:
        return Cell(cell["text"], None)
    if box["coord_origin"] != "TOPLEFT":
        raise UnreadableTable(f"unknown origin of positions: {box['coord_origin']}")
    left, top, right, bottom = (round(box[side], 1) for side in "ltrb")
    return Cell(cell["text"], (left, top, right, bottom))


class Docling:
    """Docling with exact table structure, without OCR: a page without text is an error."""

    def __init__(self) -> None:
        # Imported here, so that the rest works where Docling is not installed, as in CI.
        from docling.datamodel.base_models import InputFormat
        from docling.datamodel.pipeline_options import (
            PdfPipelineOptions,
            TableFormerMode,
            TableStructureOptions,
        )
        from docling.document_converter import DocumentConverter, PdfFormatOption

        structure = TableStructureOptions(mode=TableFormerMode.ACCURATE)
        options = PdfPipelineOptions(do_ocr=False, table_structure_options=structure)
        pdf = PdfFormatOption(pipeline_options=options)
        self._converter = DocumentConverter(format_options={InputFormat.PDF: pdf})

    def tables(self, pdf: Path, first: int, last: int) -> list[PageTable]:
        document = self._converter.convert(pdf, page_range=(first, last)).document
        return page_tables(document.export_to_dict(), range(first, last + 1))


def read_report(docling: Docling, report: Report, raw: Path) -> list[Statement]:
    statements = []
    for name, place in report.statements.items():
        tables = docling.tables(raw / report.pdf.file, *place.pages)
        statements.append(read_statement(report.id, name, tables, place.printed_offset))
    return statements


def sample(facts: Sequence[ParsedFact], number: int, seed: int) -> list[ParsedFact]:
    """Choose figures at random. The same seed gives the same choice."""
    chosen = random.Random(seed).sample(sorted(facts, key=lambda fact: fact.id), number)
    return sorted(chosen, key=lambda fact: (fact.report, fact.page_pdf, fact.row_no, -fact.year))


def main() -> int:
    parser = argparse.ArgumentParser(description="Read the statements of the reports.")
    parser.add_argument("reports", nargs="*", help="ids from the manifest; all if none is given")
    parser.add_argument("--raw", type=Path, default=Path("data/raw"))
    parser.add_argument("--sample", type=int, default=0, help="print this many random figures")
    parser.add_argument("--seed", type=int, default=1)
    options = parser.parse_args()

    reports = [r for r in load().reports if not options.reports or r.id in options.reports]
    if unknown := set(options.reports) - {report.id for report in reports}:
        parser.error(f"not in the manifest: {', '.join(sorted(unknown))}")

    docling = Docling()
    facts: list[ParsedFact] = []
    for report in reports:
        started = time.monotonic()
        for statement in read_report(docling, report, options.raw):
            facts += statement.facts
            number, problems = len(statement.facts), statement.problems
            print(f"{report.id} {statement.name}: {number} figures, {len(problems)} problems")
            print("".join(f"    {problem}\n" for problem in problems), end="", flush=True)
        print(f"{report.id}: {time.monotonic() - started:.0f} s", flush=True)
    print(f"{len(facts)} figures")

    if options.sample:
        print("\n| No. | Report | PDF page | Line | Year | Figure |\n|---|---|---|---|---|---|")
        for number, fact in enumerate(sample(facts, options.sample, options.seed), start=1):
            place = f"{fact.report} | {fact.page_pdf} | {fact.label}"
            print(f"| {number} | {place} | {fact.year} | {fact.printed} |")
    return 0


if __name__ == "__main__":
    sys.exit(main())
