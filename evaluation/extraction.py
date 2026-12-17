"""Compare our figures with the ones the companies tagged themselves.

    python -m evaluation.extraction                  the figures in the database
    python -m evaluation.extraction --first-reading  also those of the first parser alone

Two figures are a pair if statement, label, occurrence and year are the same. The value is never
used to find a pair, because that would hide the errors that are to be counted.
"""

import argparse
import sys
from collections import Counter
from collections.abc import Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from itertools import groupby
from pathlib import Path
from typing import Literal

import duckdb

from analyst.config import Settings
from evaluation.xbrl import Tagged, load_package, plain, tagged_figures
from ingest.database import read_statements
from ingest.manifest import load
from ingest.parse import ParsedFact

Result = Literal["right", "wrong", "sign", "scale", "missing", "not tagged"]
SCALES = {10**power for power in (3, 6, 9)}


@dataclass(frozen=True)
class Pair:
    statement: str
    label: str
    year: int
    ours: ParsedFact | None
    theirs: Tagged | None

    @property
    def result(self) -> Result:
        if self.ours is None:
            return "missing"
        if self.theirs is None:
            return "not tagged"
        ours, theirs = self.ours.value, self.theirs.value
        if ours == theirs:
            return "right"
        if ours == -theirs:
            return "sign"
        if ours and theirs and max(ours / theirs, theirs / ours) in SCALES:
            return "scale"
        return "wrong"


def compare(facts: Iterable[ParsedFact], tagged: Iterable[Tagged]) -> list[Pair]:
    """Pair every figure. What finds no partner stays in the list."""
    ours = {}
    for fact in facts:
        ours[(fact.statement, plain(fact.label), fact.occurrence, fact.year)] = fact
    result = []
    for figure in tagged:
        key = (figure.statement, plain(figure.label), figure.occurrence, figure.year)
        result.append(
            Pair(figure.statement, figure.label, figure.year, ours.pop(key, None), figure)
        )
    left = (Pair(fact.statement, fact.label, fact.year, fact, None) for fact in ours.values())
    return [*result, *left]


def _line(title: str, pairs: Sequence[Pair]) -> str:
    counts = Counter(pair.result for pair in pairs)
    tagged = len(pairs) - counts["not tagged"]
    paired = tagged - counts["missing"]
    cells = [
        tagged, f"{paired / tagged:.1%}", counts["right"],
        f"{counts['right'] / paired:.1%}" if paired else "-",
        counts["wrong"], counts["sign"], counts["scale"], counts["missing"], counts["not tagged"],
    ]  # fmt: skip
    return f"| {title} | " + " | ".join(map(str, cells)) + " |"


def table(reports: Mapping[str, Sequence[Pair]]) -> Iterator[str]:
    """A line for each statement, each company, and all."""
    head = "Tagged | Found | Right | of those found | Wrong | Sign | Scale | Missing | Not tagged"
    yield f"| Report | Statement | {head} |"
    yield "|" + "---|" * 11
    for report, pairs in reports.items():
        for statement in dict.fromkeys(pair.statement for pair in pairs):
            title = f"{report} | {statement.replace('_', ' ')}"
            yield _line(title, [pair for pair in pairs if pair.statement == statement])
    for company, ids in groupby(reports, key=lambda report: report.split("-")[0]):
        yield _line(f"**{company.upper()}** | ", [pair for id_ in ids for pair in reports[id_]])
    yield _line("**all** | ", [pair for pairs in reports.values() for pair in pairs])


def differences(reports: Mapping[str, Sequence[Pair]]) -> Iterator[str]:
    """Every pair that is not right, with the page, so that a person can look at it."""
    yield "| Report | Statement | Label | Year | Ours | Tagged | Result | PDF page |"
    yield "|" + "---|" * 8
    for report, pairs in reports.items():
        for pair in pairs:
            if pair.result == "right":
                continue
            ours = pair.ours.printed if pair.ours else ""
            theirs = f"{pair.theirs.value:,f}" if pair.theirs else ""
            page = pair.ours.page_pdf if pair.ours else ""
            place = f"{report} | {pair.statement.replace('_', ' ')} | {pair.label} | {pair.year}"
            yield f"| {place} | {ours} | {theirs} | {pair.result} | {page} |"


def other_periods(reports: Mapping[str, Sequence[Pair]]) -> Iterator[str]:
    """Figures tagged for another year than the one above their column."""
    for report, pairs in reports.items():
        for pair in pairs:
            if pair.theirs and pair.theirs.tagged_year != pair.year:
                yield f"- {report}: {pair.label}, {pair.year}: tagged for {pair.theirs.tagged_year}"


def describe(title: str, reports: Mapping[str, Sequence[Pair]]) -> Iterator[str]:
    yield f"## {title}\n"
    yield from table(reports)
    yield "\n### Every figure that is not right\n"
    lines = list(differences(reports))
    yield from lines if len(lines) > 2 else ["none"]
    yield ""


def main() -> int:
    parser = argparse.ArgumentParser(description="Compare our figures with the tagged ones.")
    parser.add_argument("--first-reading", action="store_true", help="also the first parser alone")
    parser.add_argument("--raw", type=Path, default=Path("data/raw"))
    options = parser.parse_args()

    reports = load().reports
    tagged = {report.id: tagged_figures(load_package(report.id)) for report in reports}
    if options.first_reading:
        from ingest.run import PdfReader

        reader = PdfReader(options.raw)
        first = {
            report.id: compare(
                [fact for s in reader.statements(report) for fact in s.facts], tagged[report.id]
            )
            for report in reports
        }
        print("\n".join(describe("Before: the first parser alone", first)))

    with duckdb.connect(str(Settings.from_env().database), read_only=True) as db:
        facts = [fact for statement in read_statements(db) for fact in statement.facts]
    final = {
        report.id: compare([f for f in facts if f.report == report.id], tagged[report.id])
        for report in reports
    }
    print("\n".join(describe("After: the figures in the database", final)))
    print("## Tagged for another year than the column they stand in\n")
    print("\n".join(other_periods(final)) or "none")
    wrong = sum(pair.result != "right" for pairs in final.values() for pair in pairs)
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
