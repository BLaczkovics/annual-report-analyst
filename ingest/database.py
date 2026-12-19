"""The DuckDB file: its tables, and the way between rows and the records of the parser."""

from collections.abc import Iterable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from pathlib import Path

import duckdb

from ingest.check import Check
from ingest.chunk import Passage
from ingest.manifest import Report
from ingest.parse import ParsedFact, Statement

TABLES = ("reports", "facts", "checks", "chunks")

SCHEMA = """
CREATE TABLE reports (
    id VARCHAR PRIMARY KEY, company VARCHAR, fiscal_year INTEGER, title VARCHAR,
    sha256 VARCHAR, url VARCHAR, fingerprint VARCHAR
);
CREATE TABLE facts (
    id VARCHAR PRIMARY KEY, report_id VARCHAR, statement VARCHAR, row_no INTEGER, label VARCHAR,
    occurrence INTEGER, item VARCHAR, year INTEGER, value DECIMAL(38, 2), value_printed VARCHAR,
    currency VARCHAR, scale BIGINT, marks VARCHAR, page_pdf INTEGER, page_printed INTEGER,
    bbox DOUBLE[], parser VARCHAR, remark VARCHAR, status VARCHAR
);
-- passed is empty if a line is missing: the rule then says nothing
-- signs: 1 or -1 for each of fact_ids; empty if the rule does not say what made up the total
CREATE TABLE checks (
    id VARCHAR PRIMARY KEY, report_id VARCHAR, statement VARCHAR, year INTEGER, rule VARCHAR,
    fact_ids VARCHAR[], expected DECIMAL(38, 2), actual DECIMAL(38, 2), passed BOOLEAN,
    missing VARCHAR[], hints VARCHAR[], signs INTEGER[]
);
CREATE TABLE chunks (
    id VARCHAR PRIMARY KEY, report_id VARCHAR, kind VARCHAR, section VARCHAR, text VARCHAR,
    page_pdf INTEGER, page_printed INTEGER, embedding FLOAT[1024]
);
"""

_COLUMNS = """
    SELECT table_name, column_name, data_type FROM duckdb_columns()
    WHERE database_name = ? ORDER BY table_name, column_index
"""

DB = duckdb.DuckDBPyConnection


def create(path: Path) -> DB:
    db = duckdb.connect(str(path))
    db.execute(SCHEMA)
    return db


@contextmanager
def together(db: DB) -> Iterator[None]:
    """Write all rows or none. Also a hundred times faster than one row at a time."""
    db.begin()
    try:
        yield
    except BaseException:
        db.rollback()
        raise
    db.commit()


def attach_old(db: DB, path: Path) -> dict[str, str]:
    """Open the last database beside the new one. Return the fingerprint of each report in it."""
    if not path.exists():
        return {}
    name = str(path).replace("'", "''")
    db.execute(f"ATTACH '{name}' AS _last_run (READ_ONLY)")
    (new,) = db.execute("SELECT current_database()").fetchone() or ("",)
    if db.execute(_COLUMNS, ["_last_run"]).fetchall() != db.execute(_COLUMNS, [new]).fetchall():
        return {}  # from an older version of this program
    return dict(db.execute("SELECT id, fingerprint FROM _last_run.reports").fetchall())


def copy_report(db: DB, report_id: str) -> None:
    """Take a report over from the last database."""
    for table in TABLES:
        column = "id" if table == "reports" else "report_id"
        db.execute(
            f"INSERT INTO {table} SELECT * FROM _last_run.{table} WHERE {column} = ? ORDER BY id",
            [report_id],
        )


def write_report(db: DB, report: Report, fingerprint: str) -> None:
    title = f"{report.company} annual report {report.fiscal_year}"
    values = [report.id, report.company, report.fiscal_year, title]
    values += [report.pdf.sha256, str(report.pdf.url), fingerprint]
    db.execute("INSERT INTO reports VALUES (?, ?, ?, ?, ?, ?, ?)", values)


def write_statements(
    db: DB,
    statements: Iterable[Statement],
    items: Mapping[str, str],
    remarks: Mapping[str, str],
) -> None:
    """The status is added later, because it also depends on the next report."""
    rows = [
        [
            fact.id, fact.report, fact.statement, fact.row_no, fact.label, fact.occurrence,
            items.get(fact.id), fact.year, fact.value, fact.printed, fact.currency, fact.scale,
            fact.marks, fact.page_pdf, fact.page_printed, fact.box and list(fact.box), fact.parser,
            remarks.get(items.get(fact.id, "")),
        ]
        for statement in statements
        for fact in statement.facts
    ]  # fmt: skip
    db.executemany(f"INSERT INTO facts VALUES ({'?, ' * 18} NULL)", rows)


def write_checks(db: DB, checks: Sequence[Check]) -> None:
    rows = [
        [
            f"{check.report}/{number:03}", check.report, check.statement, check.year, check.rule,
            list(check.fact_ids), check.expected, check.actual, check.passed,
            list(check.missing), list(check.hints), list(check.signs),
        ]
        for number, check in enumerate(checks)
    ]  # fmt: skip
    db.executemany("INSERT INTO checks VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", rows)


def write_passages(db: DB, found: Iterable[Passage], vectors: Iterable[list[float]]) -> None:
    rows = [
        [p.id, p.report, p.kind, p.section, p.text, p.page_pdf, p.page_printed, vector]
        for p, vector in zip(found, vectors, strict=True)
    ]
    db.executemany("INSERT INTO chunks VALUES (?, ?, ?, ?, ?, ?, ?, ?)", rows)


def write_statuses(db: DB, statuses: Mapping[str, str]) -> None:
    db.executemany(
        "UPDATE facts SET status = ? WHERE id = ?", [[s, i] for i, s in statuses.items()]
    )


def read_statements(db: DB) -> list[Statement]:
    """The figures of all reports, in the order of the pages."""
    rows = db.execute("""
        SELECT report_id, statement, row_no, label, occurrence, year, value, value_printed,
               currency, scale, marks, page_pdf, page_printed, bbox, parser
        FROM facts ORDER BY report_id, page_pdf, statement, row_no, year DESC
    """).fetchall()
    found: dict[tuple[str, str], list[ParsedFact]] = {}
    for *values, box, parser in rows:
        place = (*box,) if box else None
        fact = ParsedFact(*values, place, parser)  # type: ignore[call-arg]
        found.setdefault((fact.report, fact.statement), []).append(fact)
    return [Statement(*key, tuple(facts), ()) for key, facts in found.items()]


def read_checks(db: DB) -> list[Check]:
    rows = db.execute("""
        SELECT report_id, statement, year, rule, fact_ids, expected, actual, passed, missing, hints,
               signs
        FROM checks ORDER BY id
    """).fetchall()
    return [
        Check(*values, tuple(ids), expected, actual, passed, *map(tuple, lists))  # type: ignore[call-arg]
        for (*values, ids, expected, actual, passed), lists in ((r[:8], r[8:]) for r in rows)
    ]
