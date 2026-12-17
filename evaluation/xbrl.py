"""The figures the companies tagged themselves, as an answer key for our extraction.

    python -m evaluation.xbrl

reads the official packages in data/raw with Arelle, and stores the tagged rows of the statements in
evaluation/tagged. The first run needs the internet, because Arelle downloads the IFRS taxonomies.

Only the evaluation uses this. The app never sees it, or the comparison would prove nothing.
"""

import json
import sys
from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

from ingest.download import fetch
from ingest.manifest import Report, load

TAGGED = Path(__file__).with_name("tagged")
CACHE = Path.home() / ".cache" / "arelle"

ASSETS = "ifrs-full:Assets"
CASH = "ifrs-full:CashFlowsFromUsedInOperatingActivities"
REVENUE = ("ifrs-full:Revenue", "ifrs-full:RevenueFromContractsWithCustomers")
COMPREHENSIVE = "ifrs-full:ComprehensiveIncome"
KNOWN = (ASSETS, CASH, *REVENUE, COMPREHENSIVE)

_HTML = "{http://www.w3.org/1999/xhtml}"
_MINUS = ("(", "-", "\N{MINUS SIGN}", "\N{EN DASH}")


@dataclass(frozen=True)
class Cell:
    """One tagged figure in a row of a table."""

    column: int  # from 0, and a cell over two columns counts as two
    printed: str
    value: Decimal  # as tagged, in full units
    concept: str
    year: int  # of the period in the tag
    sheets: tuple[str, ...]  # the statements of the taxonomy that contain the concept
    with_dimension: bool  # for a part of the group or of equity


@dataclass(frozen=True)
class Row:
    table: int | None
    label: str
    cells: tuple[Cell, ...]


@dataclass(frozen=True)
class Package:
    sheets: Mapping[str, tuple[str, ...]]  # which of the KNOWN concepts each sheet contains
    rows: tuple[Row, ...]


@dataclass(frozen=True)
class Tagged:
    """A tagged figure, described like one of ours."""

    statement: str
    label: str
    occurrence: int
    year: int  # of the column
    value: Decimal  # as tagged, with the sign that is printed
    concept: str
    tagged_year: int


def statement_of(concepts: Iterable[str]) -> str:
    found = set(concepts)
    if ASSETS in found:
        return "balance_sheet"
    if CASH in found:
        return "cash_flow"
    if found.intersection(REVENUE):
        return "comprehensive_income" if COMPREHENSIVE in found else "income_statement"
    if COMPREHENSIVE in found:
        return "other_comprehensive_income"
    raise ValueError(f"cannot tell which statement has the concepts {sorted(found)}")


def plain(label: str) -> str:
    """Compare labels without spaces, case, footnote stars and kinds of dash. Words must match."""
    return "".join(label.replace("\N{EN DASH}", "-").replace("*", "").split()).casefold()


def tagged_figures(package: Package) -> list[Tagged]:
    """Find the statement of each table, and the year of each column."""
    tables: dict[int, list[Row]] = {}
    for row in package.rows:
        if row.table is not None:
            tables.setdefault(row.table, []).append(row)

    result = []
    seen: Counter[tuple[str, str]] = Counter()
    for rows in tables.values():
        cells = [cell for row in rows for cell in row.cells]
        if any(cell.with_dimension for cell in cells):
            continue  # changes in equity, which we do not read
        (sheet, _), *_ = Counter(sheet for cell in cells for sheet in cell.sheets).most_common(1)
        statement = statement_of(package.sheets[sheet])
        # Most figures of a column belong to its year. Opening balances are tagged a year earlier.
        years = {
            column: Counter(c.year for c in cells if c.column == column).most_common(1)[0][0]
            for column in {cell.column for cell in cells}
        }
        for row in rows:
            key = (statement, plain(row.label))
            seen[key] += 1
            for cell in row.cells:
                negative = cell.printed.startswith(_MINUS)
                value = -abs(cell.value) if negative else abs(cell.value)
                result.append(
                    Tagged(statement, row.label, seen[key], years[cell.column], value,
                           cell.concept, cell.year)
                )  # fmt: skip
    return result


def _cell(saved: list[Any]) -> Cell:
    column, printed, value, concept, year, sheets, with_dimension = saved
    return Cell(column, printed, Decimal(value), concept, year, tuple(sheets), with_dimension)


def load_package(report: str, folder: Path = TAGGED) -> Package:
    found = json.loads((folder / f"{report}.json").read_text(encoding="utf-8"))
    rows = (Row(table, label, tuple(map(_cell, cells))) for table, label, cells in found["rows"])
    return Package({name: tuple(known) for name, known in found["sheets"].items()}, tuple(rows))


def save_package(package: Package, path: Path) -> None:
    """One row of the table on one line, so that a person can read it."""
    rows = [
        json.dumps(
            [row.table, row.label, [[c.column, c.printed, str(c.value), c.concept, c.year,
                                     c.sheets, c.with_dimension] for c in row.cells]],
            ensure_ascii=False,
        )
        for row in package.rows
    ]  # fmt: skip
    sheets = json.dumps(package.sheets)
    text = f'{{"sheets": {sheets},\n"rows": [\n' + ",\n".join(rows) + "\n]}\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def read_package(file: Path) -> Package:
    """Read a package with Arelle, the open reference program for XBRL."""
    from arelle import XbrlConst
    from arelle.api.Session import Session
    from arelle.RuntimeOptions import RuntimeOptions

    options = RuntimeOptions(
        entrypointFile=str(file),
        internetConnectivity="online",  # for taxonomies that are not in the cache
        cacheDirectory=str(CACHE),
        keepOpen=True,
        logFile="logToStdErr",
        logLevel="WARNING",
    )
    CACHE.mkdir(parents=True, exist_ok=True)
    with Session() as session:
        session.run(options)
        (model,) = session.get_models()
        if model.errors:
            raise ValueError(f"{file.name}: Arelle reports {sorted(set(model.errors))}")
        sheets: dict[str, set[str]] = {}
        for uri in model.relationshipSet(XbrlConst.parentChild).linkRoleUris:
            relations = model.relationshipSet(XbrlConst.parentChild, uri).modelRelationships
            sheets[uri.rsplit("/", 1)[-1]] = {str(r.toModelObject.qname) for r in relations}
        rows = _rows((fact for fact in model.facts if fact.isNumeric), sheets)
    known = {name: tuple(c for c in KNOWN if c in found) for name, found in sheets.items()}
    return Package(known, rows)


def _rows(facts: Iterable[Any], sheets: Mapping[str, set[str]]) -> tuple[Row, ...]:
    """Group the tagged figures by the row of the table they are printed in."""
    tables: dict[Any, int] = {}
    labels: dict[Any, str] = {}
    cells: dict[Any, list[Cell]] = {}
    for fact in sorted(facts, key=lambda fact: int(fact.objectIndex)):
        row = _around(fact, "tr")
        in_row = [] if row is None else [c for c in row if c.tag in (f"{_HTML}td", f"{_HTML}th")]
        place = _around(fact, "td")
        before = in_row[: in_row.index(place)] if place in in_row else []
        column = sum(int(cell.get("colspan", 1)) for cell in before)
        period = fact.context.endDatetime - timedelta(days=1)  # Arelle gives the midnight after it
        concept = str(fact.qname)
        names = tuple(sorted(name for name, found in sheets.items() if concept in found))
        printed, value = _text(fact if place is None else place), Decimal(str(fact.xValue))
        with_dimension = bool(fact.context.qnameDims)
        cells.setdefault(row, []).append(
            Cell(column, printed, value, concept, period.year, names, with_dimension)
        )
        labels[row] = _text(in_row[0]) if in_row else ""
    result = []
    for row, found in cells.items():
        table = None if row is None else tables.setdefault(_around(row, "table"), len(tables))
        result.append(Row(table, labels[row], tuple(found)))
    return tuple(result)


def _around(element: Any, tag: str) -> Any:
    while element is not None and element.tag != f"{_HTML}{tag}":
        element = element.getparent()
    return element


def _text(element: Any) -> str:
    return " ".join("".join(element.itertext()).split())


def store(report: Report, raw: Path) -> Package:
    package = read_package(fetch(report.esef, raw))
    save_package(package, TAGGED / f"{report.id}.json")
    return package


def main() -> int:
    raw = Path(sys.argv[1] if len(sys.argv) > 1 else "data/raw")
    for report in load().reports:
        found = Counter(figure.statement for figure in tagged_figures(store(report, raw)))
        print(f"{report.id}: {dict(found)}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
