"""Run the searches of search_test.yaml, and show where the first fitting passage stands.

    python -m evaluation.search data/search.duckdb

The questions go to the search word for word. In the app, the model rewrites them first.
"""

import re
import sys
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import duckdb
import yaml

from analyst.config import Settings
from analyst.llm import LLM
from analyst.rag.search import search as find
from analyst.store import Store
from analyst.types import Passage
from ingest.chunk import read_passages, write_passages
from ingest.manifest import Report, load
from ingest.seed import SCHEMA

HERE = Path(__file__).parent
FIRST = 20  # as many passages as the search hands on


def questions() -> dict[int, str]:
    """The questions by number, from the table in analyst_questions.md."""
    text = (HERE / "analyst_questions.md").read_text(encoding="utf-8")
    rows = re.findall(r"^\| (\d+) \| (.+?) \|", text, re.MULTILINE)
    return {int(number): question for number, question in rows}


def rank(found: list[Passage], kind: str, pages: list[int]) -> int | None:
    """Position of the first passage from one of the pages, from 1."""
    places = [n for n, p in enumerate(found, 1) if p.kind == kind and p.page_pdf in pages]
    return places[0] if places else None


def build(path: Path, reports: list[Report], llm: LLM, raw: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.unlink(missing_ok=True)
    with duckdb.connect(str(path)) as db:
        db.execute(SCHEMA)
        for report in reports:
            started = time.monotonic()
            title = f"{report.company} annual report {report.fiscal_year}"
            db.execute(
                "INSERT INTO reports VALUES (?, ?, ?, ?, ?, ?)",
                [report.id, report.company, report.fiscal_year, title, report.pdf.sha256,
                 str(report.pdf.url)],
            )  # fmt: skip
            found = read_passages(report, raw)
            read = time.monotonic()
            vectors = llm.embed([passage.searched for passage in found])
            embedded = time.monotonic()
            write_passages(db, found, vectors)
            print(
                f"{report.id}: {len(found)} passages, read in {read - started:.0f} s,"
                f" embedded in {embedded - read:.0f} s",
                file=sys.stderr,
                flush=True,
            )


def run(store: Store, llm: LLM, searches: list[dict[str, Any]]) -> Iterator[str]:
    asked = questions()
    companies = {report.id: report for report in load().reports}
    hits = alone = 0
    yield "| No. | Question | Looked for in | By meaning alone | Place | First result |"
    yield "|---|---|---|---|---|---|"
    for search in searches:
        report = companies[search["report"]]
        text = asked[search["question"]]
        place_of = (report.company, [report.fiscal_year])
        (vector,) = llm.embed([text])
        fitting = (search["kind"], search["pages"])
        meaning = rank(store.search(*place_of, vector, FIRST), *fitting)  # type: ignore[arg-type]
        found = find(store, llm, text, *place_of, limit=FIRST)  # type: ignore[arg-type]
        place = rank(found, *fitting)
        hits += place is not None
        alone += meaning is not None
        pages = ", ".join(map(str, search["pages"]))
        first = f"{found[0].kind}, p. {found[0].page_pdf}, {found[0].section[:60]}"
        yield (
            f"| {search['question']} | {text} | {report.id}, {search['kind']}, p. {pages}"
            f" | {meaning or 'not found'} | {place or 'not found'} | {first} |"
        )
    yield f"\nFitting passage among the first {FIRST}: {hits} of {len(searches)} searches."
    yield f"By meaning alone: {alone} of {len(searches)}."


def main() -> int:
    path = Path(sys.argv[1])
    llm = LLM(Settings.from_env())
    build(path, load().reports, llm, Path("data/raw"))
    searches = yaml.safe_load((HERE / "search_test.yaml").read_text(encoding="utf-8"))["searches"]
    print("\n".join(run(Store(path), llm, searches)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
