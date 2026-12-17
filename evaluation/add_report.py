"""Show that a report is added by configuration only, and that a second run gives the same.

    python -m evaluation.add_report

Reads all reports but the last one, adds the entry of the last one to the manifest, runs again,
and compares the result with a run that reads all reports from scratch.
"""

import difflib
import sys
import tempfile
from pathlib import Path

import duckdb

from analyst.config import Settings
from analyst.llm import LLM
from ingest.database import TABLES
from ingest.manifest import MANIFEST, load
from ingest.run import Outcome, PdfReader, describe, ingest

RAW = Path("data/raw")


def without_last_report(text: str) -> str:
    return text[: text.rindex("\n  - id: ")].rstrip() + "\n"


def run(manifest: Path, database: Path) -> Outcome:
    settings = Settings.from_env()
    reports = load(manifest).reports
    embed = LLM(settings).embed
    return ingest(reports, database, PdfReader(RAW), embed, settings.embedding_model)


def compare(one: Path, other: Path) -> list[str]:
    """Compare every table. Vectors are compared by their direction."""
    result = []
    with duckdb.connect() as db:
        for name, path in (("one", one), ("other", other)):
            db.execute(f"ATTACH '{path}' AS {name} (READ_ONLY)")
        for table in TABLES:
            columns = "* EXCLUDE (embedding)" if table == "chunks" else "*"
            rows = [
                db.execute(f"SELECT {columns} FROM {name}.{table} ORDER BY id").fetchall()
                for name in ("one", "other")
            ]
            result.append(f"{table}: {len(rows[0])} rows, same: {rows[0] == rows[1]}")
        (lowest,) = db.execute("""
            SELECT min(array_cosine_similarity(a.embedding, b.embedding))
            FROM one.chunks a JOIN other.chunks b USING (id)
        """).fetchone() or (0,)
        result.append(f"vectors: lowest similarity of a pair {lowest:.6f} (1 = same direction)")
    return result


def main() -> int:
    text = MANIFEST.read_text(encoding="utf-8")
    with tempfile.TemporaryDirectory() as folder:
        small, step_by_step = Path(folder, "manifest.yaml"), Path(folder, "added.duckdb")
        small.write_text(without_last_report(text), encoding="utf-8")
        before = run(small, step_by_step)
        added = run(MANIFEST, step_by_step)
        run(MANIFEST, Path(folder, "complete.duckdb"))
        compared = compare(step_by_step, Path(folder, "complete.duckdb"))

    print("## The only change between the first and the second run\n\n```diff")
    lines = difflib.unified_diff(
        without_last_report(text).splitlines(), text.splitlines(), "before", "after", n=1
    )
    print("\n".join(line.rstrip("\n") for line in lines) + "\n```\n")
    print("## First run\n")
    print(f"Read: {', '.join(dict.fromkeys(stage.report for stage in before.stages))}\n")
    print("## Second run\n")
    print("\n".join(describe(added)))
    print("\n## Compared with one run that reads all reports from scratch\n")
    print("\n".join(f"- {line}" for line in compared))
    return 1 if before.failed or added.failed or any("False" in line for line in compared) else 0


if __name__ == "__main__":
    sys.exit(main())
