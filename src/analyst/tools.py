"""What the steps of a plan use: look up a figure, calculate a ratio, explain a change.

No model is involved, and nothing is guessed. A tool either gives a result with its sources, or
says which figure stands in the way.
"""

from collections.abc import Iterable, Sequence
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
        fact = store.fact(company, item, year)
        if fact is None:
            result.missing.append(f"{company}, {words(item)}, {year}")
        elif fact.status == "failed":
            result.errors.append(_failed(fact))
        else:
            result.facts.append(fact)
    return result


def compute_ratio(store: Store, company: str, name: Ratio, years: Iterable[int]) -> StepResult:
    """Calculate a ratio for each year, with all its inputs from one report."""
    result = StepResult()
    definition, needed = RATIOS[name], RATIOS[name].inputs
    for year in years:
        reports: dict[str, dict[Item, Fact]] = {}  # the latest first
        for item in needed:
            for fact in store.versions(company, item, year):
                reports.setdefault(fact.report, {})[item] = fact
        complete = [found for found in reports.values() if len(found) == len(needed)]
        cannot = f"{company}'s {words(name)} for {year} cannot be calculated"
        if not complete:
            known = max(reports.values(), key=len, default={})
            names = ", ".join(words(item) for item in needed if item not in known)
            result.errors.append(f"{cannot}: not in one report with the rest: {names}.")
            continue

        def calculate(found: dict[Item, Fact], year: int = year) -> Calculation:
            if reason := _unusable(found.values()):
                raise ValueError(reason)
            return Calculation(
                label=words(name),
                company=company,
                year=year,
                value=definition.calculate({item: fact.value for item, fact in found.items()}),
                unit=definition.unit,
                formula=definition.formula,
                inputs=tuple(found[item] for item in needed),
            )

        try:
            now = calculate(complete[0])
        except ValueError as error:
            result.errors.append(f"{cannot}: {error}.")
            continue
        if len(complete) > 1 and any(fact.status == "restated" for fact in now.inputs):
            try:
                now = now.model_copy(update={"original": calculate(complete[-1])})
            except ValueError as error:
                result.errors.append(f"{cannot} on the figures first published: {error}.")
        result.calculations.append(now)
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
        pairs = [
            (old[f.report], f) for f in store.versions(company, item, after) if f.report in old
        ]
        if not pairs:
            result.errors.append(f"{cannot}: no report gives both years.")
        elif reason := _unusable(pairs[0]):
            result.errors.append(f"{cannot}: {reason}.")
        else:
            parts = _parts(store, *pairs[0])
            result.changes.append(Change(old=pairs[0][0], new=pairs[0][1], parts=parts))
    if last - first > 1 and len(result.changes) == last - first:
        ends = store.fact(company, item, first), store.fact(company, item, last)
        if ends[0] and ends[1]:
            result.changes.append(Change(old=ends[0], new=ends[1]))
    return result


def _parts(store: Store, old: Fact, new: Fact) -> tuple[Part, ...]:
    before, after = _lines(store, old), _lines(store, new)
    if before.keys() != after.keys():  # the sum of one year was not confirmed
        return ()
    parts = [
        Part(old=before[row][1], new=fact, effect=sign * (fact.value - before[row][1].value))
        for row, (sign, fact) in after.items()
    ]
    return tuple(sorted((p for p in parts if p.effect), key=lambda p: -abs(p.effect)))


def _lines(store: Store, total: Fact, sign: int = 1) -> dict[str, tuple[int, Fact]]:
    """The lowest lines a total is made of, by their place in the statement."""
    result: dict[str, tuple[int, Fact]] = {}
    for own, fact in store.parts(total):
        below = {} if fact.item in _WHOLE else _lines(store, fact, sign * own)
        result |= below or {fact.id.rsplit("/", 1)[0]: (sign * own, fact)}
    return result


def _unusable(facts: Iterable[Fact]) -> str | None:
    """Name the figures a calculation must not use."""
    reasons = {"failed": "did not pass its checks", "unchecked": "is not covered by any check"}
    found = [f"{f.label}, {f.year}, {reasons[f.status]}" for f in facts if f.status in reasons]
    return "; ".join(found) or None


def _failed(fact: Fact) -> str:
    rules = "; ".join(check.rule for check in fact.checks if not check.passed)
    return (
        f"{fact.label} of {fact.company} for {fact.year} is not available: the figure read from"
        f" PDF page {fact.page_pdf} of the {fact.report} does not fit this sum: {rules}."
    )
