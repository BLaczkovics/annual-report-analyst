"""Check every figure with the sums of its statement, and give it a status.

    python -m ingest.check                  read all reports, check them, show what failed
    python -m ingest.check mol-2025 --rules the same for one report, with every rule

How a statement adds up is written by hand in ingest/companies. Nothing is inferred and nothing is
corrected. The tolerance is zero, so a misread last digit fails.
"""

import argparse
import sys
from collections import Counter
from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass
from decimal import Decimal
from itertools import pairwise
from pathlib import Path
from typing import Annotated, Literal, get_args

import yaml
from pydantic import Field, model_validator

from ingest.manifest import Report, StatementName, Strict, load
from ingest.parse import Docling, ParsedFact, Statement, read_report

COMPANIES = Path(__file__).with_name("companies")
MINUS = "\N{MINUS SIGN}"
LABELS = "Labels stand beside their figures"

Status = Literal["validated", "unchecked", "restated", "failed"]
Label = str  # as printed; "(2nd)" at the end means the second line with this label
Elsewhere = Annotated[dict[StatementName, Label], Field(min_length=1, max_length=1)]
Key = tuple[str, str, int]  # statement, name of the line, occurrence


class Rule(Strict):
    """total = parts - minus, or total = all lines from first to last.

    Without `last`, the range ends at the line above the total.
    """

    total: Label
    parts: tuple[Label | Elsewhere, ...] = ()
    minus: tuple[Label | Elsewhere, ...] = ()
    first: Label | None = None
    last: Label | None = None
    without: tuple[Label, ...] = ()

    @model_validator(mode="after")
    def clear(self) -> "Rule":
        named, ranged = self.parts or self.minus, self.last or self.without
        if bool(self.first) == bool(named) or (ranged and not self.first):
            raise ValueError(f"{self.total}: give either parts and minus, or a range from first")
        return self


class Company(Strict):
    company: str
    same_line: dict[Label, list[Label]] = Field(default={})  # other wordings of a line
    items: dict[StatementName, dict[str, Label]]
    checks: dict[StatementName, list[Rule]]


@dataclass(frozen=True)
class Check:
    """One rule applied to one year."""

    report: str
    statement: str
    year: int | None
    rule: str  # with the labels as printed
    fact_ids: tuple[str, ...]
    expected: Decimal | None  # the total as printed
    actual: Decimal | None  # what its parts add up to
    passed: bool | None  # None: a line is missing, so the rule says nothing
    missing: tuple[str, ...] = ()
    hints: tuple[str, ...] = ()

    @property
    def difference(self) -> Decimal | None:
        if self.expected is None or self.actual is None:
            return None
        return self.expected - self.actual


@dataclass(frozen=True)
class Difference:
    """The same line and year with another value in the next report."""

    earlier: ParsedFact
    later: ParsedFact


class MissingLine(Exception):
    """The rule names a line that was not read."""


def load_company(name: str) -> Company:
    path = COMPANIES / f"{name.lower()}.yaml"
    return Company.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))


def _plain(label: str) -> str:
    return " ".join(label.split()).casefold()


class _Lines:
    """The lines of one report, found by statement, label and occurrence."""

    def __init__(self, company: Company, statements: Iterable[Statement]) -> None:
        same = {
            _plain(other): _plain(name)
            for name, others in company.same_line.items()
            for other in others
        }
        self.facts: dict[Key, dict[int, ParsedFact]] = {}
        self.order: dict[str, list[Key]] = {}
        self.years: dict[str, list[int]] = {}
        self.doubtful = {fact_id for statement in statements for fact_id in statement.doubtful}
        for statement in statements:
            rows: dict[int, dict[int, ParsedFact]] = {}
            for fact in statement.facts:
                rows.setdefault(fact.row_no, {})[fact.year] = fact
            seen: Counter[str] = Counter()
            keys = self.order[statement.name] = []
            for _, facts in sorted(rows.items()):
                label = _plain(next(iter(facts.values())).label)
                name = same.get(label, label)
                seen[name] += 1
                key = (statement.name, name, seen[name])
                self.facts[key] = facts
                keys.append(key)
            found = {fact.year for fact in statement.facts}
            self.years[statement.name] = sorted(found, reverse=True)
        self._same = same

    def key(self, statement: str, label: Label) -> Key:
        name = _plain(label)
        first = name.removesuffix(" (2nd)")
        return statement, self._same.get(first, first), 1 if first == name else 2

    def fact(self, key: Key, year: int, label: Label) -> ParsedFact:
        """A figure with a label in doubt counts as missing. It proves nothing about others."""
        row = self.facts.get(key, {})
        if year not in row or row[year].id in self.doubtful:
            raise MissingLine(label)
        return row[year]

    def printed(self, key: Key) -> Label:
        return next(iter(self.facts[key].values())).label

    def between(self, statement: str, rule: Rule) -> list[Key]:
        """The lines of a rule that names a range."""
        assert rule.first is not None
        keys = self.order[statement]
        places = []
        for label in (rule.first, rule.last or rule.total):
            key = self.key(statement, label)
            if key not in keys:
                raise MissingLine(label)
            places.append(keys.index(key))
        start, end = places[0], places[1] + bool(rule.last)
        without = {self.key(statement, label) for label in rule.without}
        if end <= start or not without <= set(keys[start:end]):
            raise ValueError(f"{statement}, {rule.total}: the range does not fit the statement")
        return [key for key in keys[start:end] if key not in without]


def check_report(company: Company, statements: Sequence[Statement]) -> list[Check]:
    """Apply all rules of the company to every year of a report."""
    lines = _Lines(company, statements)
    rules = {str(name): found for name, found in company.checks.items()}
    result = []
    for statement in statements:
        if statement.doubtful:
            result.append(
                Check(statement.report, statement.name, None, LABELS, statement.doubtful,
                      None, None, False)
            )  # fmt: skip
        for rule in rules.get(statement.name, []):
            for year in lines.years[statement.name]:
                result.append(_apply(rule, statement, year, lines))
    return result


def _apply(rule: Rule, statement: Statement, year: int, lines: _Lines) -> Check:
    missing: list[str] = []
    terms: list[tuple[int, ParsedFact]] = []

    def add(sign: int, key: Key, label: Label) -> None:
        try:
            terms.append((sign, lines.fact(key, year, label)))
        except MissingLine:
            missing.append(label)

    add(1, lines.key(statement.name, rule.total), rule.total)
    if rule.first:
        try:
            for key in lines.between(statement.name, rule):
                add(1, key, lines.printed(key))
        except MissingLine as error:
            missing.append(str(error))
    for sign, parts in ((1, rule.parts), (-1, rule.minus)):
        for part in parts:
            place, label = next(iter(part.items())) if isinstance(part, dict) else (
                statement.name, part)  # fmt: skip
            add(sign, lines.key(place, label), label)

    if missing:
        text = f"{rule.total}: cannot be checked"
        names = tuple(dict.fromkeys(missing))
        return Check(statement.report, statement.name, year, text, (), None, None, None, names)

    (_, total), *parts_found = terms
    actual = sum((sign * fact.value for sign, fact in parts_found), Decimal(0))
    return Check(
        report=statement.report,
        statement=statement.name,
        year=year,
        rule=_text(total, parts_found),
        fact_ids=tuple(fact.id for _, fact in terms),
        expected=total.value,
        actual=actual,
        passed=actual == total.value,
        hints=_hints(total, parts_found, actual),
    )


def _text(total: ParsedFact, parts: list[tuple[int, ParsedFact]]) -> str:
    text = ""
    for sign, fact in parts:
        text += f" {MINUS} " if sign < 0 else " + " if text else ""
        text += fact.label
        if fact.statement != total.statement:
            text += f" ({fact.statement.replace('_', ' ')})"
    return f"{total.label} = {text}"


def _hints(
    total: ParsedFact, parts: list[tuple[int, ParsedFact]], actual: Decimal
) -> tuple[str, ...]:
    """Name each figure that would make the sum fit if digits were missing at its end."""
    gap = total.value - actual
    needed = [(total, actual), *((fact, fact.value + sign * gap) for sign, fact in parts)]
    hints = []
    for fact, value in needed:
        printed, full = fact.value / fact.scale, value / fact.scale
        if not printed or printed % 1 or full % 1 or (printed < 0) != (full < 0):
            continue
        short, long = str(abs(int(printed))), str(abs(int(full)))
        if len(long) > len(short) and long.startswith(short):
            hints.append(f"{fact.label}: {fact.printed} would fit as {int(full):,}")
    return tuple(hints)


def compare_reports(
    company: Company, earlier: Sequence[Statement], later: Sequence[Statement]
) -> list[Difference]:
    """Find the figures that the later report gives with another value for the same year."""
    old, new = _Lines(company, earlier), _Lines(company, later)
    return [
        Difference(fact, changed)
        for key, facts in old.facts.items()
        for year, fact in facts.items()
        if key in new.facts
        and (changed := new.facts[key].get(year))
        and changed.value != fact.value
    ]


def status_of(
    fact: ParsedFact, checks: Iterable[Check], differences: Iterable[Difference] = ()
) -> Status:
    """Explain the status by the checks alone: whoever lists them can see why."""
    return statuses([fact], checks, differences)[fact.id]


def statuses(
    facts: Iterable[ParsedFact], checks: Iterable[Check], differences: Iterable[Difference] = ()
) -> dict[str, Status]:
    """Give `checks` of both reports with `differences`: a figure counts as restated only if both
    values passed. Otherwise the difference may be a misread figure, not a change by the company.
    """
    passed: set[str] = set()
    failed: set[str] = set()
    for check in checks:
        if check.passed is not None:
            (passed if check.passed else failed).update(check.fact_ids)
    passed -= failed
    pairs = [{pair.earlier.id, pair.later.id} for pair in differences]
    restated = {fact_id for pair in pairs if pair <= passed for fact_id in pair}

    def status(fact: ParsedFact) -> Status:
        if fact.id in failed:
            return "failed"
        if fact.id not in passed:
            return "unchecked"
        return "restated" if fact.id in restated else "validated"

    return {fact.id: status(fact) for fact in facts}


def find_items(
    company: Company, statements: Sequence[Statement]
) -> tuple[dict[str, str], list[str]]:
    """Return the item of each figure that has one, and the items that were not found."""
    lines = _Lines(company, statements)
    found: dict[str, str] = {}
    missing = []
    for statement, items in company.items.items():
        for item, label in items.items():
            facts = lines.facts.get(lines.key(statement, label))
            if facts is None:
                missing.append(item)
                continue
            found |= {fact.id: item for fact in facts.values()}
    return found, missing


def read_and_check(reports: Sequence[Report], raw: Path) -> tuple[list[Statement], list[Check]]:
    docling = Docling()
    statements: list[Statement] = []
    checks: list[Check] = []
    for report in reports:
        read = read_report(docling, report, raw)
        statements += read
        checks += check_report(load_company(report.company), read)
        print(f"read {report.id}", file=sys.stderr, flush=True)
    return statements, checks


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


def main() -> int:
    parser = argparse.ArgumentParser(description="Check the statements with their own sums.")
    parser.add_argument("reports", nargs="*", help="ids from the manifest; all if none is given")
    parser.add_argument("--raw", type=Path, default=Path("data/raw"))
    parser.add_argument("--rules", action="store_true", help="list every sum that was right")
    options = parser.parse_args()

    reports = [r for r in load().reports if not options.reports or r.id in options.reports]
    if unknown := set(options.reports) - {report.id for report in reports}:
        parser.error(f"not in the manifest: {', '.join(sorted(unknown))}")
    statements, checks = read_and_check(reports, options.raw)
    differences = find_differences(reports, statements)
    print("\n".join(show(statements, checks, differences, options.rules)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
