"""From the draft of the model to the plan of the app. No model is involved.

The model decides which steps a question needs. Code settles everything that can be read in the
question itself: years, companies, and what the reports do not have.
"""

import re
from collections.abc import Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from typing import get_args

from analyst import calculations
from analyst import question as read
from analyst.calculations import Lines
from analyst.claims import names_no_line
from analyst.dates import parts_of_a_year
from analyst.plans import (
    MAX_STEPS,
    CalculationStep,
    Draft,
    Formula,
    NarrativeStep,
    Plan,
    RatioStep,
    Refusal,
    Step,
    Written,
    WrittenCalculation,
    WrittenChange,
    WrittenFigure,
    WrittenNarrative,
    WrittenOutside,
    tidy,
)
from analyst.ratios import RATIOS, Ratio
from analyst.types import Item

# "EBIT" in small letters is taken for EBITDA by the model.
_EBIT: dict[Item | Ratio, Item | Ratio] = {
    "ebitda": "operating_profit",
    "ebitda_margin": "operating_margin",
}

_PROFITS: frozenset[Item | Ratio] = frozenset(
    {"operating_profit", "operating_margin", "ebitda", "ebitda_margin", "net_margin", "revenue"}
)
# The model takes the closest name on its list, although the text has to be searched for these.
_NOT_THE_SAME: tuple[tuple[str, frozenset[Item | Ratio]], ...] = (
    (r"\bgross (?:margin|profit)", _PROFITS),
    (r"\binterest (?:expense|cost)", frozenset({"finance_costs", "interest_paid"})),
    (r"\bafter (?:the )?dividend", frozenset({"free_cash_flow"})),
    (r"\bebit\b", frozenset({"ebitda_to_interest_paid"})),
)


@dataclass(frozen=True)
class Reports:
    """What the database has."""

    years: Sequence[int]  # of the figures
    by_company: Mapping[str, Sequence[int]]  # the years that have a report
    lines: Lines = field(default_factory=Lines)

    @property
    def companies(self) -> list[str]:
        return list(self.by_company)

    @property
    def latest(self) -> int:
        return max(self.years)


def settle(question: str, draft: Draft, reports: Reports, picked: Formula | None = None) -> Plan:
    """Turn a draft into steps that fit the question, or into a refusal with its reason."""
    steps = tidy(_steps(question, draft, reports, picked))
    others = _others(question, draft.other_companies, reports.companies)
    missing = _missing(question, draft, steps, others, reports)
    if reason := _refusal(question, draft, steps, others, reports):
        return Plan(not_covered=missing, refusal=reason)
    return Plan(steps=steps, not_covered=missing, full=len(draft.steps) == MAX_STEPS)


def needs_lines(question: str, draft: Draft, lines: Lines) -> bool:
    """Say whether the model has to pick lines of the statements, in a second call.

    Also if it wants to search the text for an amount: the statements may have it.
    """
    if parts_of_a_year(question):
        return False
    if any(isinstance(step, WrittenCalculation) or _is_wrong(step, lines) for step in draft.steps):
        return True
    searches = [step for step in draft.steps if isinstance(step, WrittenNarrative)]
    return read.asks_how_much(question) and any(
        not calculations.known_line(step.company, step.topic, lines) for step in searches
    )


def _steps(question: str, draft: Draft, reports: Reports, picked: Formula | None) -> Iterator[Step]:
    asked, lines = read.years(question, reports.latest), reports.lines
    period = read.names_a_period(question, draft.period)
    # "Is it rising?" needs two years, also if the question names none.
    direction = read.asks_for_a_direction(question) and not asked.meant and not period
    named = read.companies(question, reports.companies)
    meant = named or reports.companies
    others = _others(question, draft.other_companies, reports.companies)
    worked_out: list[Step] = []
    planned: set[int] = set()
    if picked:
        picked = calculations.for_people(question, picked, lines)
        latest = {name: max(years) for name, years in reports.by_company.items()}
        worked_out = calculations.steps(
            question, picked, direction, asked, period, reports.years, latest, lines
        )
        planned = {year for step in worked_out for year in step.years}
    if read.means_every_year(question):
        planned, period = set(reports.years), True
    # What a report says about a later year is in its text.
    is_amount = (
        read.asks_how_much(question)
        and not parts_of_a_year(question)
        and not any(year > max(reports.years) for year in asked.meant)
    )

    def figure(company: str, item: str, wanted: Iterable[int], change: bool) -> Iterator[Step]:
        if years := _years_for(company, wanted, change, asked, period, reports):
            yield calculations.line(company, item, years, change)

    for written in draft.steps:
        if isinstance(written, WrittenNarrative):
            own = [written.company]
            item = calculations.known_line(written.company, written.topic, lines)
            if item and is_amount:
                yield from figure(written.company, item, written.years, direction)
            elif (
                worked_out
                and picked
                and is_amount
                and calculations.covers(picked, written.topic, own, lines)
            ):
                yield from worked_out
            else:
                searched = written.years if period else []
                yield _search(written.company, written.topic, asked, reports, searched)
        elif isinstance(written, WrittenOutside):
            # The reports may say something after all, such as a credit rating.
            if not read.asks_for_advice(question):
                for company in named:
                    yield _search(company, written.asks, asked, reports)
        elif parts_of_a_year(question):
            continue  # the statements hold full years only
        elif isinstance(written, WrittenCalculation) or _is_wrong(written, lines):
            items = _items(question, written.asks, meant, lines, worked_out)
            for company, item in items:
                yield from figure(company, item, planned, direction)
            if not items:
                yield from worked_out
            if not (items or worked_out):
                for company in meant:
                    yield _search(company, written.asks, asked, reports)
                continue
            if not picked:
                continue
            for part in (lost := calculations.missing(picked, lines)):
                if part in others:
                    continue
                for company in read.companies(part, meant) or meant:
                    yield _search(company, part, asked, reports)
            if not lost and not items:
                for company in calculations.without_a_line(picked, named):
                    yield _search(company, written.asks, asked, reports)
        elif _is_another(written):
            searched = written.years if period else []
            yield _search(written.company, written.asks, asked, reports, searched)
        else:
            change = direction or isinstance(written, WrittenChange)
            printed = calculations.known_line(written.company, written.asks, lines)
            if printed and printed not in {*get_args(Item), *RATIOS}:
                yield from figure(written.company, printed, written.years, change)
            elif years := _years_for(
                written.company, written.years, change, asked, period, reports
            ):
                yield _figure(question, written, change, years)


def _items(
    question: str,
    asks: str,
    companies: Sequence[str],
    lines: Lines,
    worked_out: Sequence[Step],
) -> list[tuple[str, str]]:
    """The figures to give in place of a calculation, if the question needs none.

    Either the step is one figure with a name, or figures are compared or averaged.
    """
    first = calculations.known_line(companies[0], asks, lines)
    if first:
        return [(who, calculations.known_line(who, asks, lines) or first) for who in companies]
    if any(isinstance(step, CalculationStep | RatioStep) for step in worked_out) or (
        read.asks_to_calculate(question) and not names_no_line(question)
    ):
        return []
    return [(who, item) for who in companies for item in calculations.named_in(asks, who, lines)]


def _missing(
    question: str, draft: Draft, steps: Sequence[Step], others: Sequence[str], reports: Reports
) -> list[str]:
    """What the question names and the reports do not have."""
    topics = [step.topic for step in steps if isinstance(step, NarrativeStep)]
    kinds = WrittenFigure | WrittenChange | WrittenCalculation
    figures = any(isinstance(w, kinds) for w in draft.steps)
    missing = [name for name in others if not any(read.contains(t, name) for t in topics)]
    if not topics:
        outside = [step.asks for step in draft.steps if isinstance(step, WrittenOutside)]
        missing += [topic for topic in outside if read.contains(question, topic)]
    if figures:
        missing += parts_of_a_year(question)
    for year in read.years(question, reports.latest).named:
        # A report can well say something about a later year, so a search for it is no mistake.
        if year not in reports.years and (figures or not topics or year < reports.latest):
            missing.append(str(year))
    return list(dict.fromkeys(missing))


def _refusal(
    question: str, draft: Draft, steps: Sequence[Step], others: Sequence[str], reports: Reports
) -> Refusal | None:
    if not steps:
        outside = [step for step in draft.steps if isinstance(step, WrittenOutside)]
        years = read.years(question, reports.latest).named
        if others or len(outside) < len(draft.steps) or (years and not outside):
            return "not_covered"
        return "off_topic" if outside else "no_question"
    if read.companies(question, reports.companies):
        return None
    if others and not read.means_all_companies(question):
        return "not_covered"  # the model took companies of the reports instead
    figures = [step for step in steps if not isinstance(step, NarrativeStep)]
    if figures and {name for step in steps for name in _owners(step)} != set(reports.companies):
        return "no_company"  # it was told to plan for all of them, so the question means another
    return None


def _owners(step: Step) -> set[str]:
    return {t.company for t in step.terms} if isinstance(step, CalculationStep) else {step.company}


def _is_wrong(written: Written, lines: Lines) -> bool:
    """Say whether the model gave a figure the name of a line that has nothing to do with it."""
    if not isinstance(written, WrittenFigure | WrittenChange) or written.name in _EBIT:
        return False  # EBIT is settled in _figure
    return calculations.is_another_line(written.company, written.name, written.asks, lines)


def _is_another(written: WrittenFigure | WrittenChange) -> bool:
    """Say whether the question asks for something else than the name the model gave it."""
    return any(
        written.name in names and re.search(words, written.asks, re.IGNORECASE)
        for words, names in _NOT_THE_SAME
    )


def _figure(
    question: str, written: WrittenFigure | WrittenChange, change: bool, years: list[int]
) -> Step:
    """Decide between a line and a ratio."""
    name = written.name
    said = written.asks if re.search("ebitda", question, re.IGNORECASE) else question
    if name in _EBIT and re.search(r"\bebit\b", said, re.IGNORECASE):
        name = _EBIT[name]
    values = {"company": written.company, "years": years}
    if name in RATIOS:
        return RatioStep.model_validate(values | {"name": name, "change": change})
    return calculations.line(written.company, name, years, change)


def _years_for(
    company: str,
    planned: Iterable[int],
    change: bool,
    asked: read.Years,
    period: bool,
    reports: Reports,
) -> list[int]:
    """The years of a figure. Empty if the question names only years without figures."""
    if asked.meant:
        wanted = set(asked.meant) & set(reports.years)
        if not wanted:
            return []
        if change and len(asked.meant) == 1:
            return _since_the_year_before(wanted)
        before = {min(wanted) - 1} if len(asked.meant) == 1 else set()  # to compare with
        years = set(planned) & (wanted | before)
        if not years & wanted or asked.meant > set(asked.named):  # or a period, such as "since"
            years = wanted
    elif period and planned:
        years = set(planned)
    else:
        years = {max(reports.by_company[company])}
    return _since_the_year_before(years) if change else sorted(years)


def _since_the_year_before(years: Iterable[int]) -> list[int]:
    """A change in one year is the change since the year before."""
    found = set(years)
    return sorted(found if len(found) > 1 else {min(found) - 1, *found})


def _search(
    company: str, topic: str, asked: read.Years, reports: Reports, written: Iterable[int] = ()
) -> NarrativeStep:
    """Search the reports that were asked for, else those the model chose, else the latest."""
    own = set(reports.by_company[company])
    chosen, wanted = set(written) & own, asked.meant & own
    if wanted and not chosen & wanted:
        chosen = set(wanted)
    return NarrativeStep(company=company, topic=topic, years=sorted(chosen or {max(own)}))


def _others(question: str, names: Iterable[str], known: Sequence[str]) -> list[str]:
    """The companies without a report. Ignores what is not in the question."""
    own = {name.casefold() for name in known}
    if not read.companies(question, known):  # the model may not mention the one it cannot plan for
        names = [*names, *read.owners(question)]
    found = [n for n in names if read.contains(question, n) and n.casefold() not in own]
    return list(dict.fromkeys(found))
