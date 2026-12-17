"""Build the database from the statement that was entered by hand.

python -m ingest.seed data/analyst.duckdb
"""

import sys
from pathlib import Path
from typing import Any

import duckdb
import yaml

from ingest.manifest import load

SEED = Path(__file__).parent / "seed" / "mol-2025-balance-sheet.yaml"

SCHEMA = """
CREATE TABLE reports (
    id VARCHAR PRIMARY KEY, company VARCHAR, fiscal_year INTEGER, title VARCHAR,
    sha256 VARCHAR, url VARCHAR
);
CREATE TABLE facts (
    id VARCHAR PRIMARY KEY, report_id VARCHAR, statement VARCHAR, row_no INTEGER, label VARCHAR,
    occurrence INTEGER, item VARCHAR, year INTEGER, value DECIMAL(38, 2), value_printed VARCHAR,
    currency VARCHAR, scale BIGINT, marks VARCHAR, page_pdf INTEGER, page_printed INTEGER,
    bbox DOUBLE[], parser VARCHAR, status VARCHAR
);
CREATE TABLE checks (
    id INTEGER PRIMARY KEY, report_id VARCHAR, statement VARCHAR, rule VARCHAR,
    fact_ids VARCHAR[], expected DECIMAL(38, 2), actual DECIMAL(38, 2), tolerance DECIMAL(38, 2),
    passed BOOLEAN
);
CREATE TABLE chunks (
    id VARCHAR PRIMARY KEY, report_id VARCHAR, kind VARCHAR, section VARCHAR, text VARCHAR,
    page_pdf INTEGER, page_printed INTEGER, embedding FLOAT[1024]
);
"""


def build(path: Path, seed: dict[str, Any]) -> None:
    """Write a new database. Every figure must be covered by a check, and every check must pass."""
    report = next(report for report in load().reports if report.id == seed["report"])
    offset = report.statements[seed["statement"]].printed_offset
    labels = [row["label"] for row in seed["rows"]]
    values = [int(row["printed"].replace(",", "")) * seed["scale"] for row in seed["rows"]]
    ids = [f"{seed['report']}/{seed['statement']}/{n}/{seed['year']}" for n in range(len(labels))]

    path.unlink(missing_ok=True)
    with duckdb.connect(str(path)) as db:
        db.execute(SCHEMA)
        title = f"{report.company} annual report {report.fiscal_year}"
        db.execute(
            "INSERT INTO reports VALUES (?, ?, ?, ?, ?, ?)",
            [
                report.id, report.company, report.fiscal_year, title,
                report.pdf.sha256, str(report.pdf.url),
            ],
        )  # fmt: skip

        covered: set[int] = set()
        for number, check in enumerate(seed["checks"]):
            total = labels.index(check["total"])
            if "first" in check:
                parts = list(range(labels.index(check["first"]), total))
            else:
                parts = [labels.index(label) for label in check["parts"]]
            actual = sum(values[part] for part in parts)
            rule = f"{check['total']} = " + " + ".join(labels[part] for part in parts)
            if actual != values[total]:
                raise ValueError(f"{rule}: the parts add up to {actual}, not {values[total]}")
            rows = [total, *parts]
            covered |= set(rows)
            db.execute(
                "INSERT INTO checks VALUES (?, ?, ?, ?, ?, ?, ?, 0, true)",
                [number, report.id, seed["statement"], rule, [ids[r] for r in rows],
                 values[total], actual],
            )  # fmt: skip

        for n, row in enumerate(seed["rows"]):
            if n not in covered:
                raise ValueError(f"no check covers {row['label']}")
            db.execute(
                "INSERT INTO facts VALUES"
                " (?, ?, ?, ?, ?, 1, ?, ?, ?, ?, ?, ?, '', ?, ?, NULL, 'by hand', 'validated')",
                [
                    ids[n], report.id, seed["statement"], n, row["label"], row.get("item"),
                    seed["year"], values[n], row["printed"], seed["currency"], seed["scale"],
                    seed["page_pdf"], seed["page_pdf"] - offset,
                ],
            )  # fmt: skip


def main() -> int:
    path = Path(sys.argv[1])
    build(path, yaml.safe_load(SEED.read_text(encoding="utf-8")))
    print(f"wrote {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
