"""Run the searches of search_test.yaml, and show where the first fitting passage stands.

    python -m evaluation.search

The questions go to the search word for word. In the app, the model rewrites them first.
"""

import re
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import yaml

from analyst.config import Settings
from analyst.llm import LLM
from analyst.rag.search import search as find
from analyst.store import Store
from analyst.types import Passage
from ingest.manifest import load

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
    settings = Settings.from_env()
    searches = yaml.safe_load((HERE / "search_test.yaml").read_text(encoding="utf-8"))["searches"]
    print("\n".join(run(Store(settings.database), LLM(settings), searches)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
