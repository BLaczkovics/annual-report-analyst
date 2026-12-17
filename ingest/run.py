"""Read and check the reports.

python -m ingest.run                   all reports: read twice, check, show what failed
python -m ingest.run mol-2025 --rules  one report, with every sum that was right
"""

import argparse
import sys
import time
from collections import Counter
from collections.abc import Iterator, Sequence
from dataclasses import dataclass, field
from decimal import Decimal
from itertools import pairwise
from pathlib import Path
from typing import get_args

from ingest.check import (
    Check,
    Difference,
    Status,
    check_report,
    compare_reports,
    load_company,
    statuses,
)
from ingest.fallback import Choice, Pdfplumber, choose, disagreements, read_again
from ingest.manifest import Report, load
from ingest.normalise import UnreadableTable
from ingest.parse import Docling, Statement, read_report


@dataclass
class Result:
    """What was read from the reports, and what the checks say about it."""

    statements: list[Statement] = field(default_factory=list)
    checks: list[Check] = field(default_factory=list)
    choices: list[Choice] = field(default_factory=list)
    disagreements: list[str] = field(default_factory=list)


def read_and_check(reports: Sequence[Report], raw: Path) -> Result:
    docling = Docling()
    result = Result()
    for report in reports:
        started = time.monotonic()
        company = load_company(report.company)
        first = read_report(docling, report, raw)
        second = {}
        words = Pdfplumber(raw / report.pdf.file).words
        for statement in first:
            try:
                second[statement.name] = read_again(statement, words)
            except UnreadableTable as error:
                result.disagreements.append(f"{report.id}, {statement.name}: {error}")
        statements, choices = choose(company, first, second)
        replaced = {choice.statement for choice in choices if choice.kept != "docling"}
        for statement in first:
            if statement.name in second and statement.name not in replaced:
                found = disagreements(statement, second[statement.name])
                result.disagreements += [f"{report.id}, {statement.name}: {line}" for line in found]
        result.statements += statements
        result.choices += choices
        result.checks += check_report(company, statements)
        seconds = time.monotonic() - started
        status = f"{report.id}: {seconds:.0f} s, {len(choices)} tables with a problem"
        print(status, file=sys.stderr, flush=True)
    return result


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
    return "" if value is None else f"{value / scale:,f}"


def show(
    statements: Sequence[Statement],
    checks: Sequence[Check],
    differences: Sequence[Difference],
    with_rules: bool,
) -> Iterator[str]:
    """Describe the result in lines of Markdown."""
    facts = {fact.id: fact for statement in statements for fact in statement.facts}
    status = statuses(facts.values(), checks, differences)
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
            if check.year and (part is None or (check.report, check.statement)
                               == (part.report, part.name))
        )  # fmt: skip
        title = f"{part.report} | {part.name.replace('_', ' ')}" if part else "**all** | "
        cells = [len(chosen), *(counts[name] for name in names)]
        cells += [results[passed] for passed in (True, False, None)]
        yield f"| {title} | " + " | ".join(str(cell) for cell in cells) + " |"

    yield "\n## Wrong, or impossible because a line was not read\n"
    if all(check.passed for check in checks):
        yield "none"
    for check in checks:
        statement, year = check.statement.replace("_", " "), check.year or "all years"
        place = f"- {check.report}, {statement}, {year}"
        if check.passed is None:
            yield f"{place}: {check.rule}, missing: {', '.join(check.missing)}"
        elif not check.passed and check.year is None:
            lines = dict.fromkeys(facts[f].label or "(no label)" for f in check.fact_ids)
            yield f"{place}: label in doubt: {'; '.join(lines)}"
        elif not check.passed:
            scale = facts[check.fact_ids[0]].scale
            yield f"{place}: {check.rule}: {_amount(check.expected, scale)} is printed, " \
                  f"the parts give {_amount(check.actual, scale)}"  # fmt: skip
            yield from (f"  - digits missing? {hint}" for hint in check.hints)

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


def show_second_reading(result: Result) -> Iterator[str]:
    yield "\n## Tables with a problem, read again\n"
    yield "| Report | Statement | Sums right with Docling | with pdfplumber | Kept |"
    yield "|---|---|---|---|---|"
    for choice in result.choices:
        statement = choice.statement.replace("_", " ")
        second = "unreadable" if choice.second is None else choice.second
        yield f"| {choice.report} | {statement} | {choice.first} | {second} | {choice.kept} |"
    yield "\n## All other tables: lines where the two parsers disagree\n"
    yield from (f"- {line}" for line in result.disagreements or ["none"])


def main() -> int:
    parser = argparse.ArgumentParser(description="Check the statements with their own sums.")
    parser.add_argument("reports", nargs="*", help="ids from the manifest; all if none is given")
    parser.add_argument("--raw", type=Path, default=Path("data/raw"))
    parser.add_argument("--rules", action="store_true", help="list every sum that was right")
    options = parser.parse_args()

    reports = [r for r in load().reports if not options.reports or r.id in options.reports]
    if unknown := set(options.reports) - {report.id for report in reports}:
        parser.error(f"not in the manifest: {', '.join(sorted(unknown))}")
    result = read_and_check(reports, options.raw)
    differences = find_differences(reports, result.statements)
    lines = [
        *show(result.statements, result.checks, differences, options.rules),
        *show_second_reading(result),
    ]
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
