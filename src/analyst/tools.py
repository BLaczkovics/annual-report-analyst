"""What the steps of a plan use: look up a figure, calculate a ratio, explain a change.

No model is involved, and nothing is guessed. A tool either gives a result with its sources, or
says which figure stands in the way.
"""

from collections.abc import Iterable, Sequence
from decimal import Decimal
from itertools import pairwise

from analyst.ratios import RATIOS, Ratio, words
from analyst.store import Store
from analyst.types import Calculation, Change, Fact, Item, Part, StepResult

# A change is explained by the lowest lines of the statement. These two stay whole, because their
# own lines would hide what happened below them.
_WHOLE: frozenset[Item] = frozenset({"operating_profit", "cash_flow_before_working_capital"})


def lookup_fact(store: Store, company: str, item: Item, years: Iterable[int]) -> StepResult:
    """Return a line of the statements. A figure that failed its checks is not given."""
    result = StepResult()
    for year in years:
        versions = store.versions(company, item, year)
        if not versions:
            result.missing.append(f"{company}, {words(item)}, {year}")
        elif (fact := versions[0]).status == "failed":
            result.errors.append(_failed(fact))
        else:
            if versions[-1].value != fact.value and versions[-1].status != "failed":
                fact = fact.model_copy(update={"first_printed": versions[-1].printed})
            result.facts.append(fact)
    result.notes += _not_comparable(store, result.facts)
    return result


def compute_ratio(store: Store, company: str, name: Ratio, years: Iterable[int]) -> StepResult:
    """Calculate a ratio for each year, with all its inputs from one report."""
    result, used = StepResult(), list[Fact]()
    definition = RATIOS[name]
    for year in years:
        cannot = f"{company}'s {words(name)} for {year} cannot be calculated"
        reports: dict[str, dict[Item, Fact]] = {}  # the latest first
        for item in definition.inputs:
            for fact in store.versions(company, item, year):
                reports.setdefault(fact.report, {})[item] = fact
        complete = [f for f in reports.values() if len(f) == len(definition.inputs)]
        if not complete:
            known = max(reports.values(), key=len, default={})
            names = ", ".join(words(item) for item in definition.inputs if item not in known)
            result.errors.append(f"{cannot}: not in one report with the rest: {names}.")
            continue
        try:
            now = _calculate(name, company, year, complete[0])
        except ValueError as error:
            result.errors.append(f"{cannot}: {error}.")
            continue
        latest = {item: store.fact(company, item, year) for item in definition.inputs}
        newer = [words(i) for i, f in latest.items() if f and f.value != complete[0][i].value]
        if newer:
            result.notes.append(
                f"{company}'s {words(name)} for {year} is on older figures ({', '.join(newer)}),"
                " changed in a later report that does not give all inputs."
            )
        if _values(complete[-1]) != _values(complete[0]):
            try:
                original = _calculate(name, company, year, complete[-1])
                now = now.model_copy(update={"original": original})
            except ValueError as error:
                result.errors.append(f"{cannot} on the figures first published: {error}.")
        used += now.inputs
        result.calculations.append(now)
    result.notes += _not_comparable(store, used)
    return result


def explain_change(store: Store, company: str, item: Item, years: Sequence[int]) -> StepResult:
    """Say how a line changed from year to year, and which lines of the same sum moved it."""
    result = StepResult()
    first, last = min(years), max(years)
    for before, after in pairwise(range(first, last + 1)):
        cannot = f"The change in {company}'s {words(item)} from {before} to {after}"
        cannot += " cannot be calculated"
        # Both years from one report: a changed figure is not compared with an original one.
        old = {fact.report: fact for fact in store.versions(company, item, before)}
        new = store.versions(company, item, after)
        pairs = [(old[fact.report], fact) for fact in new if fact.report in old]
        if not pairs:
            result.errors.append(f"{cannot}: no report gives both years.")
        elif reason := _unusable(pairs[0]):
            result.errors.append(f"{cannot}: {reason}.")
        else:
            result.changes.append(_explained(store, *pairs[0], result.notes))
            if new[0].value != pairs[0][1].value and new[0].status != "failed":
                result.notes.append(
                    f"{company} later changed its {words(item)} for {after} to {new[0].amount}."
                    f" The change from {before} is on the figures first published."
                )
    steps = result.changes[:]
    if last - first > 1 and len(steps) == last - first:
        if all(one.new.value == next_.old.value for one, next_ in pairwise(steps)):
            result.changes.append(Change(old=steps[0].old, new=steps[-1].new))
        else:
            result.notes.append(
                f"One change in {company}'s {words(item)} from {first} to {last} is not given,"
                " because the company changed a figure in between."
            )
    return result


def _calculate(name: Ratio, company: str, year: int, found: dict[Item, Fact]) -> Calculation:
    """Raises ValueError with the reason if there is no result."""
    if reason := _unusable(found.values()):
        raise ValueError(reason)
    definition = RATIOS[name]
    return Calculation(
        label=words(name),
        company=company,
        year=year,
        value=definition.calculate(_values(found)),
        unit=definition.unit,
        formula=definition.formula,
        inputs=tuple(found[item] for item in definition.inputs),
    )


def _values(found: dict[Item, Fact]) -> dict[Item, Decimal]:
    return {item: fact.value for item, fact in found.items()}


def _explained(store: Store, old: Fact, new: Fact, notes: list[str]) -> Change:
    """The change with the lines behind it, or with a note why there are none."""
    before, after = _lines(store, old), _lines(store, new)
    years = f"{old.year} to {new.year}"
    if not before and not after:
        notes.append(f"The statements do not break down {new.label}.")
    elif reason := _unusable(fact for found in (before, after) for _, fact in found.values()):
        notes.append(f"The lines behind {new.label}, {years}, are not shown: {reason}.")
    elif before.keys() != after.keys():
        notes.append(
            f"The lines behind {new.label}, {years}, are not shown: their sum is not confirmed"
            " for both years."
        )
    else:
        parts = [
            Part(old=before[row][1], new=fact, effect=sign * (fact.value - before[row][1].value))
            for row, (sign, fact) in after.items()
        ]
        parts = sorted((p for p in parts if p.effect), key=lambda p: -abs(p.effect))
        return Change(old=old, new=new, parts=tuple(parts))
    return Change(old=old, new=new)


def _lines(
    store: Store, total: Fact, sign: int = 1, above: frozenset[str] = frozenset()
) -> dict[str, tuple[int, Fact]]:
    """The lowest lines a total is made of, by their place in the statement."""
    result: dict[str, tuple[int, Fact]] = {}
    above |= {total.id}
    parts = store.parts(total)
    if any(fact.id in above for _, fact in parts):  # the same sum, written the other way round
        return {}
    for own, fact in parts:
        below = {} if fact.item in _WHOLE else _lines(store, fact, sign * own, above)
        result |= below or {fact.id.rsplit("/", 1)[0]: (sign * own, fact)}
    return result


def _not_comparable(store: Store, facts: Iterable[Fact]) -> list[str]:
    """Say if a company changed its figures between the years that are put side by side.

    The years before the change are as first published. Part of the difference between them and
    the later years can come from the change alone.
    """
    by_item: dict[tuple[str, Item], list[Fact]] = {}
    for fact in facts:
        if fact.item:
            by_item.setdefault((fact.company, fact.item), []).append(fact)
    changed: dict[tuple[str, int, int], list[str]] = {}
    for (company, item), found in by_item.items():
        for old, new in pairwise(sorted(found, key=lambda fact: fact.year)):
            for year in range(old.year + 1, new.year + 1):
                versions = store.versions(company, item, year)
                if len({version.value for version in versions}) > 1:
                    changed.setdefault((company, year, old.year), []).append(words(item))
                    break
    return [
        f"{company} changed its figures for {year} in a later report ({', '.join(items)})."
        f" Those for {old} are as first published, so the years are not fully comparable."
        for (company, year, old), items in changed.items()
    ]


def _unusable(facts: Iterable[Fact]) -> str | None:
    """Name the figures a calculation must not use."""
    reasons = {"failed": "did not pass its checks", "unchecked": "is not covered by any check"}
    found = [f"{f.label}, {f.year}, {reasons[f.status]}" for f in facts if f.status in reasons]
    return "; ".join(found) or None


def _failed(fact: Fact) -> str:
    rules = "; ".join(check.rule for check in fact.checks if not check.passed)
    return (
        f"{fact.label} of {fact.company} for {fact.year} is not available. What was read from PDF"
        f" page {fact.page_pdf} of the {fact.report} did not pass this check: {rules}."
    )
