"""Read, check and store the reports.

python -m ingest.run          read new and changed reports, and write data/analyst.duckdb
python -m ingest.run --all    read unchanged reports too, needed after a change of this program
python -m ingest.run --rules  also list every sum that was right

The report of the run goes to the output, its progress to the error output.
"""

import argparse
import hashlib
import json
import sys
import time
import traceback
from collections import Counter
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field
from decimal import Decimal
from itertools import pairwise
from pathlib import Path
from typing import Protocol, get_args

from analyst.config import Settings
from analyst.llm import LLM
from analyst.pictures import file_name
from ingest import database
from ingest.check import (
    LABELS,
    Check,
    Company,
    Difference,
    Status,
    check_report,
    compare_reports,
    find_items,
    load_company,
    statuses,
)
from ingest.chunk import Passage, read_passages
from ingest.download import fetch
from ingest.fallback import (
    Choice,
    Pdfplumber,
    Word,
    choose,
    disagreements,
    read_again,
    unconfirmed,
)
from ingest.manifest import MANIFEST, PageRange, Report, load
from ingest.normalise import UnreadableTable
from ingest.parse import Docling, ParsedFact, Statement, read_report
from ingest.pictures import draw

Embed = Callable[[Sequence[str]], list[list[float]]]


class Reader(Protocol):
    def statements(self, report: Report) -> list[Statement]: ...
    def words(self, report: Report) -> Callable[[int], list[Word]]: ...
    def passages(self, report: Report) -> list[Passage]: ...


class PdfReader:
    """Reads the PDFs, and downloads those that are missing."""

    def __init__(self, raw: Path) -> None:
        self._raw = raw
        self._docling: Docling | None = None

    def statements(self, report: Report) -> list[Statement]:
        fetch(report.pdf, self._raw)
        self._docling = self._docling or Docling()
        return read_report(self._docling, report, self._raw)

    def words(self, report: Report) -> Callable[[int], list[Word]]:
        return Pdfplumber(self._raw / report.pdf.file).words

    def passages(self, report: Report) -> list[Passage]:
        return read_passages(report, self._raw)


@dataclass(frozen=True)
class Stage:
    """How long one step took for one report."""

    report: str
    name: str
    pages: int
    seconds: float


@dataclass
class Outcome:
    """What a run did, and what is in the database after it."""

    skipped: list[str] = field(default_factory=list)
    failed: dict[str, str] = field(default_factory=dict)
    no_pictures: dict[str, str] = field(default_factory=dict)
    stages: list[Stage] = field(default_factory=list)
    choices: list[Choice] = field(default_factory=list)
    disagreements: list[str] = field(default_factory=list)
    missing_items: list[str] = field(default_factory=list)
    statements: list[Statement] = field(default_factory=list)
    checks: list[Check] = field(default_factory=list)
    differences: list[Difference] = field(default_factory=list)

    @contextmanager
    def stage(self, report: str, name: str, pages: int) -> Iterator[None]:
        started = time.monotonic()
        yield
        self.stages.append(Stage(report, name, pages, time.monotonic() - started))
        _log(f"{report}: {name}, {self.stages[-1].seconds:.1f} s")


def _log(text: str) -> None:
    print(text, file=sys.stderr, flush=True)


def ingest(
    reports: Sequence[Report],
    path: Path,
    reader: Reader,
    embed: Embed,
    model: str,
    again: bool = False,
) -> Outcome:
    """Write the database. It is replaced at the end, so it is never half written.

    A report that cannot be read does not stop the others, and keeps the data it had.
    """
    outcome = Outcome()
    path.parent.mkdir(parents=True, exist_ok=True)
    new = path.with_name(f"{path.name}.new")
    new.unlink(missing_ok=True)
    with database.create(new) as db:
        old = database.attach_old(db, path)
        written = False
        for report in reports:
            try:
                company = load_company(report.company)
                mark = fingerprint(report, company, model)
                if old.get(report.id) == mark and not again:
                    outcome.skipped.append(report.id)
                    database.copy_report(db, report.id)
                    _log(f"{report.id}: unchanged")
                    continue
                read = _read(report, company, reader, embed, outcome)
            except Exception as error:
                outcome.failed[report.id] = f"{type(error).__name__}: {error}"
                _log(f"{report.id}: FAILED\n{traceback.format_exc()}")
                if report.id in old:
                    database.copy_report(db, report.id)
                continue
            statements, checks, passages, vectors = read
            items, missing = find_items(company, statements)
            outcome.missing_items += [f"{report.id}: {item}" for item in missing]
            with database.together(db):
                database.write_report(db, report, mark)
                database.write_statements(db, statements, items, company.remarks)
                database.write_checks(db, checks)
                database.write_passages(db, passages, vectors)
            written = True

        outcome.statements = database.read_statements(db)
        outcome.checks = database.read_checks(db)
        stored = {statement.report for statement in outcome.statements}
        in_database = [report for report in reports if report.id in stored]
        outcome.differences = find_differences(in_database, outcome.statements)
        facts = [fact for statement in outcome.statements for fact in statement.facts]
        if facts:
            found = statuses(facts, outcome.checks, outcome.differences)
            with database.together(db):
                database.write_statuses(db, found)
    if not written and stored == set(old):
        new.unlink()  # the same content, but Git would see another file
    else:
        new.replace(path)
    return outcome


def fingerprint(report: Report, company: Company, model: str) -> str:
    """Changes with everything that decides how a report is read, except this program."""
    settings = [report.model_dump(mode="json", exclude={"esef"}), company.model_dump(), model]
    return hashlib.sha256(json.dumps(settings).encode()).hexdigest()


def _read(
    report: Report, company: Company, reader: Reader, embed: Embed, outcome: Outcome
) -> tuple[list[Statement], list[Check], list[Passage], list[list[float]]]:
    pages = _count(report.statements.values())
    with outcome.stage(report.id, "tables", pages):
        first = reader.statements(report)
    second = {}
    words = reader.words(report)
    with outcome.stage(report.id, "second reading", pages):
        for statement in first:
            try:
                second[statement.name] = read_again(statement, words)
            except UnreadableTable as error:
                outcome.disagreements.append(f"{report.id}, {statement.name}: {error}")
    with outcome.stage(report.id, "checks", pages):
        statements, choices = choose(company, first, second)
        checks = check_report(company, statements)
        checks += unconfirmed(checks, statements, first, second)
    outcome.choices += choices
    replaced = {choice.statement for choice in choices if choice.kept != "docling"}
    for statement in first:
        if statement.name in second and statement.name not in replaced:
            found = disagreements(statement, second[statement.name])
            outcome.disagreements += [f"{report.id}, {statement.name}: {line}" for line in found]
    pages = _count([*report.commentary, *report.notes])
    with outcome.stage(report.id, "passages", pages):
        passages = reader.passages(report)
    with outcome.stage(report.id, "vectors", pages):
        vectors = embed([passage.searched for passage in passages])
    return statements, checks, passages, vectors


def _count(places: Iterable[PageRange]) -> int:
    return sum(place.pages[1] - place.pages[0] + 1 for place in places)


def find_differences(
    reports: Sequence[Report], statements: Sequence[Statement]
) -> list[Difference]:
    """Compare each report with the next one of the same company."""
    ordered = sorted(reports, key=lambda report: (report.company, report.fiscal_year))
    result = []
    for earlier, later in pairwise(ordered):
        if (earlier.company, earlier.fiscal_year + 1) == (later.company, later.fiscal_year):
            old, new = ([s for s in statements if s.report == r.id] for r in (earlier, later))
            result += compare_reports(load_company(earlier.company), old, new)
    return result


def _amount(value: Decimal | None, scale: int) -> str:
    if value is None:
        return ""
    text = f"{value / scale:,f}"
    return text.rstrip("0").rstrip(".") if "." in text else text


def show(
    statements: Sequence[Statement],
    checks: Sequence[Check],
    differences: Sequence[Difference],
    with_rules: bool,
) -> Iterator[str]:
    """Describe the result in lines of Markdown."""
    facts = {fact.id: fact for statement in statements for fact in statement.facts}
    status = statuses(facts.values(), checks, differences)
    differing = [
        check
        for check in checks
        if check.passed is False
        and check.between_statements
        and not any(status[fact_id] == "failed" for fact_id in check.fact_ids)
    ]
    names = get_args(Status)
    head = ["Report", "Statement", "Figures", *names, "Sums right", "wrong", "impossible"]
    yield f"| {' | '.join(head)} |"
    yield "|---|---|" + "---|" * (len(names) + 4)
    for part in [*statements, None]:
        chosen = [f for f in facts if part is None or (facts[f].report, facts[f].statement)
                  == (part.report, part.name)]  # fmt: skip
        counts = Counter(status[f] for f in chosen)
        results = Counter(
            check.passed
            for check in checks
            if check.year and check not in differing
            and (part is None or (check.report, check.statement) == (part.report, part.name))
        )  # fmt: skip
        title = f"{part.report} | {part.name.replace('_', ' ')}" if part else "**all** | "
        cells = [len(chosen), *(counts[name] for name in names)]
        cells += [results[passed] for passed in (True, False, None)]
        yield f"| {title} | " + " | ".join(str(cell) for cell in cells) + " |"

    yield "\n## Wrong, or impossible because a line was not read\n"
    wrong = [check for check in checks if not check.passed and check not in differing]
    yield from _problems(wrong, facts)
    yield "\n## Printed differently in two statements\n"
    yield from _problems(differing, facts)

    yield "\n## Same year, another value in the next report\n"
    yield "| Line | Year | Value | In the next report | Status |\n|---|---|---|---|---|"
    for pair in differences:
        old, new = pair.earlier, pair.later
        yield f"| {old.report}, {new.label} | {old.year} | {old.printed} | {new.printed} " \
              f"| {status[old.id]}, {status[new.id]} |"  # fmt: skip

    yield "\n## Figures that no sum covers\n"
    uncovered = Counter((f.report, f.label) for f in facts.values() if status[f.id] == "unchecked")
    yield from (f"- {report}: {label} ({count})" for (report, label), count in uncovered.items())

    if with_rules:
        yield "\n## All sums\n"
        for check in checks:
            if check.passed and check.year:
                yield f"- {check.report}, {check.year}: {check.rule}"


def _problems(checks: Sequence[Check], facts: Mapping[str, ParsedFact]) -> Iterator[str]:
    """One line for each check that is not right."""
    if not checks:
        yield "none"
    for check in checks:
        statement, year = check.statement.replace("_", " "), check.year or "all years"
        place = f"- {check.report}, {statement}, {year}"
        if check.passed is None:
            yield f"{place}: {check.rule}, missing: {', '.join(check.missing)}"
        elif check.year is None:
            lines = dict.fromkeys(facts[f].label or "(no label)" for f in check.fact_ids)
            reason = "label in doubt" if check.rule == LABELS else "read differently"
            yield f"{place}: {reason}: {'; '.join(lines)}"
        else:
            scale = facts[check.fact_ids[0]].scale
            yield f"{place}: {check.rule}: {_amount(check.expected, scale)} is printed, " \
                  f"the parts give {_amount(check.actual, scale)}"  # fmt: skip
            yield from (f"  - digits missing? {hint}" for hint in check.hints)


def describe(outcome: Outcome, with_rules: bool = False) -> Iterator[str]:
    """The report of a run in lines of Markdown. Skipped reports are in the first table too."""
    if outcome.skipped:
        yield f"{', '.join(outcome.skipped)}: unchanged, not read again\n"
    for report, error in outcome.failed.items():
        yield f"**{report}: could not be read.** Its last data, if any, stays. {error}\n"
    for report, error in outcome.no_pictures.items():
        yield f"**{report}: no pictures of its pages.** The next run tries again. {error}\n"
    yield from show(outcome.statements, outcome.checks, outcome.differences, with_rules)

    yield "\n## Lines of the company file that were not found\n"
    yield from (f"- {item}" for item in outcome.missing_items or ["none"])

    yield "\n## Tables taken from the second parser\n"
    kept = [s for s in outcome.statements if s.facts[0].parser != "docling"]
    yield from (f"- {s.report}, {s.name.replace('_', ' ')}" for s in kept)
    if not kept:
        yield "- none"
    if outcome.stages:
        yield from _describe_reading(outcome)


def _describe_reading(outcome: Outcome) -> Iterator[str]:
    yield "\n## In this run: tables with a problem, read again\n"
    yield "| Report | Statement | Sums right with Docling | with pdfplumber | Kept |"
    yield "|---|---|---|---|---|"
    for choice in outcome.choices:
        statement = choice.statement.replace("_", " ")
        second = "unreadable" if choice.second is None else choice.second
        yield f"| {choice.report} | {statement} | {choice.first} | {second} | {choice.kept} |"
    yield "\n## In this run: lines of all other tables where the two parsers disagree\n"
    yield from (f"- {line}" for line in outcome.disagreements or ["none"])

    yield "\n## In this run: seconds\n"
    yield "| Report | Stage | Pages | Seconds | per page |\n|---|---|---|---|---|"
    for stage in outcome.stages:
        seconds = f"{stage.seconds:.1f} | {stage.seconds / stage.pages:.2f}"
        yield f"| {stage.report} | {stage.name} | {stage.pages} | {seconds} |"
    yield f"| **all** | | | {sum(stage.seconds for stage in outcome.stages):.1f} | |"


def draw_all(reports: Sequence[Report], outcome: Outcome, raw: Path, folder: Path) -> None:
    """Bring the pictures of the pages in line with the database."""
    known = {report.id for report in reports}
    for old in folder.glob(file_name("*", "*")):
        if old.name.rsplit("-", 1)[0] not in known:
            old.unlink()
    for report in reports:
        if report.id in outcome.failed:
            continue
        try:
            drawn = draw(report, raw, folder, again=report.id not in outcome.skipped)
            _log(f"{report.id}: {len(drawn)} new pictures of pages")
        except Exception as error:
            outcome.no_pictures[report.id] = f"{type(error).__name__}: {error}"
            _log(f"{report.id}: NO PICTURES\n{traceback.format_exc()}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Read, check and store the reports.")
    parser.add_argument("--all", action="store_true", help="read unchanged reports too")
    parser.add_argument("--rules", action="store_true", help="list every sum that was right")
    parser.add_argument("--manifest", type=Path, default=MANIFEST)
    parser.add_argument("--raw", type=Path, default=Path("data/raw"))
    options = parser.parse_args()

    settings = Settings.from_env()
    outcome = ingest(
        load(options.manifest).reports,
        settings.database,
        PdfReader(options.raw),
        LLM(settings).embed,
        settings.embedding_model,
        again=options.all,
    )
    folder = settings.database.parent / "pages"
    draw_all(load(options.manifest).reports, outcome, options.raw, folder)
    print("\n".join(describe(outcome, options.rules)))
    return 1 if outcome.failed or outcome.no_pictures else 0


if __name__ == "__main__":
    sys.exit(main())
