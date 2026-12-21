"""What the steps of a plan use: look up a figure, calculate a ratio, explain a change, search.

Figures involve no model, and nothing is guessed. A tool either gives a result with its sources, or
says what stands in the way. Only the search in the text of the reports uses the language model.
"""

from collections.abc import Iterable, Sequence
from decimal import Decimal
from itertools import pairwise
from typing import cast

from analyst.llm import Call
from analyst.plans import CalculationStep, NarrativeStep, Term, in_words
from analyst.question import share_or_multiple
from analyst.rag.graph import Searcher
from analyst.ratios import RATIOS, Definition, Ratio, amount, counted, words
from analyst.store import Store
from analyst.types import Calculation, Change, Fact, Item, Part, StepResult, Unit

# A change is explained by the lowest lines of the statement. These two stay whole, because their
# own lines would hide what happened below them.
_WHOLE: frozenset[Item] = frozenset({"operating_profit", "cash_flow_before_working_capital"})


def lookup_fact(store: Store, company: str, item: str, years: Iterable[int]) -> StepResult:
    """Return a line of the statements. A figure that failed its checks is not given."""
    result = StepResult()
    for year in years:
        versions = store.versions(company, item, year)
        if not versions:
            result.missing.append(f"{company}, {words(item)}, {year}")
        elif (fact := versions[0]).status == "failed":
            result.errors.append(_failed(fact))
        else:
            result.facts.append(_with_first(fact, versions))
    result.notes += _not_comparable(store, result.facts)
    return result


def compute_ratio(store: Store, company: str, name: Ratio, years: Iterable[int]) -> StepResult:
    """Calculate a ratio for each year, with all its inputs from one report."""
    result, used = StepResult(), list[Fact]()
    definition = RATIOS[name]
    for year in years:
        cannot = f"{company}'s {words(name)} for {year} cannot be calculated"
        reports = _inputs(store, company, name, year)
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
        newer = [
            words(item)
            for item, fact in latest.items()
            if fact and fact.status != "failed" and fact.value != complete[0][item].value
        ]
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


def work_out(
    store: Store,
    step: CalculationStep,
    question: str = "",
    other_years: Sequence[CalculationStep] = (),
) -> StepResult:
    """Add, subtract or divide the lines a question names. Shows what went in, with the pages.

    `other_years` is the same calculation for other years, to say if they cannot be compared.
    """
    result, name = StepResult(), in_words(step.terms)
    cannot = f"{name} ({step.company}, {step.years[-1]}) cannot be calculated"
    chosen = _chosen(store, step.terms)
    if lost := [term for term in step.terms if term not in chosen]:
        names = ", ".join(f"{t.company}, {words(t.item)}, {t.year}" for t in dict.fromkeys(lost))
        result.errors.append(f"{cannot}: not in one report with the rest: {names}.")
        return result
    facts = tuple(chosen[term] for term in step.terms)
    if reason := _unusable(facts):
        result.errors.append(f"{cannot}: {reason}.")
        return result
    if len({fact.currency for fact in facts}) > 1:
        result.errors.append(f"{cannot}: the lines are not in one currency.")
        return result
    signs = tuple(term.sign for term in step.terms)
    amounts = counted(facts, signs)
    if unclear := [
        fact.label
        for fact, sign, value in zip(facts, signs, amounts, strict=True)
        if value < 0 and not fact.item and (sign != "+" or "/" in signs)
    ]:
        result.errors.append(
            f"{cannot}: this line is printed as a negative number, which can mean a gain or a"
            f" loss: {'; '.join(unclear)}."
        )
        return result
    pairs = list(zip(signs, amounts, strict=True))

    def side(plus: str, minus: str) -> Decimal:
        added = sum((one for sign, one in pairs if sign == plus), Decimal(0))
        return added - sum((one for sign, one in pairs if sign == minus), Decimal(0))

    value = side("+", "-")
    unit: Unit = "money"
    if "/" in signs:
        if (bottom := side("/", "/-")) <= 0:
            result.errors.append(f"{cannot}: what it is divided by is not above zero.")
            return result
        value /= bottom
        unit = share_or_multiple(question) or ("percent" if abs(value) < 1 else "times")
    result.calculations.append(
        Calculation(
            label=name,
            company=step.company,
            year=step.years[-1],
            value=value,
            unit=unit,
            formula=name,
            inputs=facts,
            signs=signs,
        )
    )
    if step.not_named:
        lines = "; ".join(step.not_named)
        result.notes.append(f"Your question does not name this line, so check it: {lines}.")
    changed: dict[tuple[str, int, str], dict[str, None]] = {}
    for fact in facts:
        now = store.fact(fact.company, fact.key, fact.year)
        if now and now.value != fact.value:
            changed.setdefault((fact.company, fact.year, fact.report), {})[fact.label] = None
    for (company, year, report), labels in changed.items():
        result.notes.append(
            f"{company} later changed these lines for {year}: {'; '.join(labels)}. The result is"
            f" on the figures of the {report}."
        )
    if other_years and step.years < min(other.years for other in other_years):  # said once
        rest = [fact for other in other_years for fact in _chosen(store, other.terms).values()]
        result.notes += _not_comparable(store, [*facts, *rest])
    elif not other_years:
        result.notes += _not_comparable(store, facts)
    return result


def _chosen(store: Store, terms: Sequence[Term]) -> dict[Term, Fact]:
    """The figure for every line, for each company from one report if there is one."""
    chosen: dict[Term, Fact] = {}
    for company in dict.fromkeys(term.company for term in terms):
        own = [term for term in terms if term.company == company]
        found = _from_one_report(store, own)
        if len(found) < len(own):  # years that no report has together
            found = {}
            for year in dict.fromkeys(term.year for term in own):
                found |= _from_one_report(store, [term for term in own if term.year == year])
        chosen |= found
    return chosen


def _from_one_report(store: Store, terms: Sequence[Term]) -> dict[Term, Fact]:
    """The lines from the latest report that has all of them, else nothing."""
    reports: dict[str, dict[Term, Fact]] = {}
    for term in terms:
        versions = store.versions(term.company, term.item, term.year)
        for fact in versions:
            reports.setdefault(fact.report, {})[term] = _with_first(fact, versions)
    complete = [name for name, found in reports.items() if len(found) == len(set(terms))]
    return reports[max(complete)] if complete else {}  # the titles end with the year


def explain_change(store: Store, company: str, name: str, years: Sequence[int]) -> StepResult:
    """Say how a line or a ratio changed from year to year, and which lines moved it."""
    result = StepResult()
    first, last = min(years), max(years)
    for before, after in pairwise(range(first, last + 1)):
        cannot = f"The change in {company}'s {words(name)} from {before} to {after}"
        cannot += " cannot be calculated"
        # Both years from one report: a changed figure is not compared with an original one.
        old = _by_report(store, company, name, before)
        new = _by_report(store, company, name, after)
        pairs = [(old[report], new[report]) for report in new if report in old]
        if not pairs:
            result.errors.append(f"{cannot}: no report gives both years.")
            continue
        start, end = pairs[0]
        if isinstance(start, str) or isinstance(end, str):
            reasons = dict.fromkeys(part for part in (start, end) if isinstance(part, str))
            result.errors.append(f"{cannot}: {'; '.join(reasons)}.")
            continue
        if isinstance(start, Fact) and isinstance(end, Fact):
            change = _explained(store, start, end, result.notes)
        else:
            change = _of_ratio(RATIOS[cast(Ratio, name)], start, end)
        result.changes.append(change)
        if lines := [part.old.label for part in change.parts if part.old.status == "restated"]:
            result.notes.append(
                f"{company} later changed these lines for {before}: {'; '.join(lines)}. Their"
                " effects are on the figures of its later report."
            )
        latest = next(iter(new.values()))
        if latest is end:
            continue
        if isinstance(latest, str):
            result.notes.append(
                f"The latest report is not used for the change from {before} to {after}: {latest}."
            )
        elif latest.value != end.value:
            result.notes.append(
                f"{company} later changed its {words(name)} for {after} to {latest.amount}."
                f" The change from {before} is on the figures first published."
            )
        elif lines := [part.new.label for part in change.parts if part.new.status == "restated"]:
            result.notes.append(
                f"{company} later changed these lines for {after}: {'; '.join(lines)}. Their"
                " effects are on the figures first published."
            )
    steps = result.changes[:]
    if steps and last - first > 1:
        if len(steps) < last - first:
            reason = "a change in between cannot be calculated"
        elif any(one.new.value != next_.old.value for one, next_ in pairwise(steps)):
            reason = "the company changed a figure in between"
        else:
            result.changes.append(Change(old=steps[0].old, new=steps[-1].new))
            return result
        result.notes.append(
            f"One change in {company}'s {words(name)} from {first} to {last} is not given,"
            f" because {reason}."
        )
    return result


def _by_report(
    store: Store, company: str, name: str, year: int
) -> dict[str, Fact | Calculation | str]:
    """The figure from every report that has it, the latest first, or why it cannot be used."""
    found: dict[str, Fact | Calculation | str] = {}
    if name not in RATIOS:
        versions = store.versions(company, name, year)
        for fact in versions:
            found[fact.report] = _unusable([fact]) or _with_first(fact, versions)
        return found
    ratio = name
    for report, values in _inputs(store, company, ratio, year).items():
        if len(values) < len(RATIOS[ratio].inputs):
            continue
        try:
            found[report] = _calculate(ratio, company, year, values)
        except ValueError as error:
            found[report] = str(error)
    first = next(reversed(found.values()), None)
    if not isinstance(first, Calculation):
        return found
    for report, calculation in found.items():
        if isinstance(calculation, Calculation) and calculation.value != first.value:
            found[report] = calculation.model_copy(update={"original": first})
    return found


def _inputs(store: Store, company: str, name: Ratio, year: int) -> dict[str, dict[Item, Fact]]:
    """What each report has of the inputs, the latest report first."""
    reports: dict[str, dict[Item, Fact]] = {}
    for item in RATIOS[name].inputs:
        versions = store.versions(company, item, year)
        for fact in versions:
            reports.setdefault(fact.report, {})[item] = _with_first(fact, versions)
    return reports


def _with_first(fact: Fact, versions: Sequence[Fact]) -> Fact:
    """Add what an earlier report printed, if the company changed it."""
    first = versions[-1]
    if first.value == fact.value or first.status == "failed":
        return fact
    return fact.model_copy(update={"first_printed": first.printed})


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
        if new.item == "cash":
            notes.append(
                "What moved cash is in the cash flow statement: operating, investing and financing"
                " cash flow."
            )
        else:
            notes.append(f"No confirmed sum in the statements shows the lines behind {new.label}.")
    elif reason := _unusable(fact for found in (before, after) for _, fact in found.values()):
        notes.append(f"The lines behind {new.label}, {years}, are not shown: {reason}.")
    elif before.keys() != after.keys():
        notes.append(
            f"The lines behind {new.label}, {years}, are not shown: their sum is not confirmed"
            " for both years."
        )
    else:
        return Change(
            old=old,
            new=new,
            parts=_sorted(
                Part(
                    old=before[row][1], new=fact, effect=sign * (fact.value - before[row][1].value)
                )
                for row, (sign, fact) in after.items()
            ),
        )
    return Change(old=old, new=new)


def _of_ratio(definition: Definition, old: Fact | Calculation, new: Fact | Calculation) -> Change:
    """The change of a ratio. Only a plain sum can be split into the effects of its lines."""
    assert isinstance(old, Calculation)
    assert isinstance(new, Calculation)
    parts: list[Part] = []
    if not definition.divided_by:
        for item, start, end in zip(definition.inputs, old.inputs, new.inputs, strict=True):
            sign = 1 if item in definition.plus else -1
            effect = sign * (amount(item, end.value) - amount(item, start.value))
            parts.append(Part(old=start, new=end, effect=effect))
    return Change(old=old, new=new, parts=_sorted(parts))


def _sorted(parts: Iterable[Part]) -> tuple[Part, ...]:
    """The largest effect first, without lines that did not change."""
    return tuple(sorted((p for p in parts if p.effect), key=lambda p: -abs(p.effect)))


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

    Part of the difference between the years before the change and the later ones can come from the
    change alone. Years from one report are on the same basis.
    """
    by_item: dict[tuple[str, str], list[Fact]] = {}
    for fact in facts:
        by_item.setdefault((fact.company, fact.key), []).append(fact)
    changed: dict[tuple[str, int, int], list[str]] = {}
    for (company, item), found in by_item.items():
        for old, new in pairwise(sorted(found, key=lambda fact: fact.year)):
            if old.report == new.report:
                continue
            for year in range(old.year, new.year + 1):
                versions = [
                    fact for fact in store.versions(company, item, year) if fact.status != "failed"
                ]
                if year == old.year and versions[0].value == old.value:
                    continue  # already on the changed figure
                if len({version.value for version in versions}) > 1:
                    changed.setdefault((company, year, old.year), []).append(words(item))
                    break
    return [
        f"{company} changed its figures for {year} in a later report ({', '.join(items)})."
        f" Those for {old} are from before that change, so the years are not fully comparable."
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


def search_reports(
    searcher: Searcher, question: str, step: NarrativeStep
) -> tuple[StepResult, tuple[Call, ...]]:
    """Search the text of the reports. The question, if it is given, says what the topic is for."""
    search, calls = searcher.search(question, step.topic, step.company, step.years)
    result, pages = StepResult(search=search), search.pages()
    if search.failed:
        text = _text_of(step.company, step.years)
        result.errors.append(f"The search in {text} did not work: {step.topic}. {search.failed}")
        return result, calls
    if pages:
        reports = {p.year: p.report for p in search.found}
        where = "; ".join(f"{reports[year]}, PDF page {pages[year]}" for year in pages)
        result.notes.append(f"Passages that may help, searched for {step.topic}: {where}.")
    if without := [year for year in step.years if year not in pages]:
        text = _text_of(step.company, without)
        result.errors.append(f"I found nothing about this in {text}: {step.topic}.")
    return result, calls


def _text_of(company: str, years: Sequence[int]) -> str:
    reports = "reports" if len(years) > 1 else "report"
    return f"the text of {company}'s annual {reports} for {' and '.join(map(str, years))}"
