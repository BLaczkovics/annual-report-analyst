"""Statement pages as both parsers saw them, so that tests need neither parser nor PDF.

18 pages are from the four reports of the app, 4 from MOL's report for 2023, which is in unseen/.

docling/  Docling's real output, reduced to text and position
words/    the words of the same pages with left, top, right and bottom, from pdfplumber
"""

import json
from collections.abc import Callable
from pathlib import Path

from ingest.check import Check, Company, check_report, load_company
from ingest.chunk import Passage
from ingest.fallback import Word, read_again
from ingest.manifest import Report, load
from ingest.parse import Statement, page_tables, read_statement

HERE = Path(__file__).parent
MANIFEST = {report.id: report for report in load().reports}
REPORTS = list(MANIFEST)
(UNSEEN,) = load(HERE / "unseen" / "manifest.yaml").reports
SAVED = {**MANIFEST, UNSEEN.id: UNSEEN}


def words(report_id: str, page: int) -> list[Word]:
    text = (HERE / "words" / f"{report_id}-{page}.json").read_text(encoding="utf-8")
    return [Word(*word) for word in json.loads(text)["words"]]


def _first(report: Report) -> list[Statement]:
    result = []
    for name, place in report.statements.items():
        tables = []
        for page in range(place.pages[0], place.pages[1] + 1):
            text = (HERE / "docling" / f"{report.id}-{page}.json").read_text(encoding="utf-8")
            tables += page_tables(json.loads(text), [page])
        result.append(read_statement(report.id, name, tables, place.printed_offset))
    return result


# What each parser made of the statements, by report.
DOCLING = {report_id: _first(report) for report_id, report in SAVED.items()}


def again(report_id: str) -> dict[str, Statement]:
    """The second reading of all statements of a report."""
    return {
        statement.name: read_again(statement, lambda page: words(report_id, page))
        for statement in DOCLING[report_id]
    }


def company_of(report_id: str) -> Company:
    return load_company(SAVED[report_id].company)


def checks_of(*report_ids: str) -> list[Check]:
    """The checks of the first reading."""
    return [
        check
        for report_id in report_ids
        for check in check_report(company_of(report_id), DOCLING[report_id])
    ]


class SavedReader:
    """Reads the saved pages in place of PDFs, and notes which reports it was asked for."""

    def __init__(self, broken: str | None = None) -> None:
        self.read: list[str] = []
        self._broken = broken

    def statements(self, report: Report) -> list[Statement]:
        self.read.append(report.id)
        if report.id == self._broken:
            raise ValueError("the file cannot be read")
        return DOCLING[report.id]

    def words(self, report: Report) -> Callable[[int], list[Word]]:
        return lambda page: words(report.id, page)

    def passages(self, report: Report) -> list[Passage]:
        page = report.notes[0].pages[0]
        texts = ("first", "second")
        return [
            Passage(report.id, "notes", n, "1. Debt", f"{report.id}, {text}", page, page)
            for n, text in enumerate(texts)
        ]
