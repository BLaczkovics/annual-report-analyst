"""Plans: what the model may write, and what code makes of it. No model is involved here."""

import re
from collections import defaultdict
from collections.abc import Iterable, Sequence
from typing import Any, Literal, Self

from pydantic import BaseModel, Field, create_model

from analyst.ratios import RATIOS, Ratio
from analyst.types import Item

MAX_STEPS = 6
MAX_YEARS = 5

Refusal = Literal["no_question", "off_topic", "not_covered", "no_plan"]

_YEAR = re.compile(r"\b(?:19|20)\d\d\b")
_SINCE = re.compile(r"\b(?:since|from|after)\s+((?:19|20)\d\d)\b", re.IGNORECASE)


class FactStep(BaseModel):
    """Look up one line of the statements."""

    kind: Literal["fact"] = "fact"
    company: str
    item: Item
    years: list[int] = Field(min_length=1, max_length=MAX_YEARS)


class RatioStep(BaseModel):
    """Calculate a ratio from lines of the statements."""

    kind: Literal["ratio"] = "ratio"
    company: str
    name: Ratio
    years: list[int] = Field(min_length=1, max_length=MAX_YEARS)


class ChangeStep(BaseModel):
    """Work out how a line changed between years, and which other lines made it change."""

    kind: Literal["change"] = "change"
    company: str
    item: Item
    years: list[int] = Field(min_length=1, max_length=MAX_YEARS)


class NarrativeStep(BaseModel):
    """Search the text of the reports."""

    kind: Literal["narrative"] = "narrative"
    company: str
    topic: str
    years: list[int] = Field(min_length=1, max_length=MAX_YEARS)


Step = FactStep | RatioStep | ChangeStep | NarrativeStep


class Written(BaseModel):
    """What every step begins with when the model writes it.

    Quoting the question first keeps the model from planning everything that is related. Two
    things keep all kinds of step open to it: no field has a default value, or it could be left
    out, and all kinds begin with the same two fields, or the first word would decide the kind.
    """

    asks: str  # the part of the question the step answers, in the words of the question


class WrittenFigure(Written):
    """A fact or a ratio. The model need not know which of the two it is."""

    kind: Literal["figure"]
    company: str
    name: Item | Ratio
    years: list[int] = Field(min_length=1, max_length=MAX_YEARS)


class WrittenChange(Written):
    kind: Literal["change"]
    company: str
    name: Item | Ratio
    years: list[int] = Field(min_length=1, max_length=MAX_YEARS)


class WrittenNarrative(Written):
    kind: Literal["narrative"]
    company: str
    topic: str
    years: list[int] = Field(min_length=1, max_length=MAX_YEARS)


class WrittenOutside(Written):
    """For what annual reports never hold."""

    kind: Literal["outside"]


class Draft(BaseModel):
    """A plan as the model writes it, in this order of the fields."""

    period: str  # the words of the question that name years; empty if there are none
    other_companies: list[str]  # named in the question, but without a report
    steps: list[WrittenFigure | WrittenChange | WrittenNarrative | WrittenOutside] = Field(
        max_length=MAX_STEPS
    )


class Plan(BaseModel):
    """A plan as the app uses it. Without steps if there is nothing it could look up."""

    steps: list[Step] = []
    other_companies: list[str] = []
    outside: list[str] = []  # parts of the question that no annual report answers

    @classmethod
    def of(cls, draft: Draft, question: str, latest: int) -> Self:
        """Settle what the model leaves open: line or ratio, and the year if none was named."""
        period = draft.period.strip().casefold()
        named_years = bool(period) and period in question.casefold()
        steps = [
            settled(written, written.years if named_years else [latest])
            for written in draft.steps
            if not isinstance(written, WrittenOutside)
        ]
        outside = [step.asks for step in draft.steps if isinstance(step, WrittenOutside)]
        return cls(steps=tidy(steps), other_companies=draft.other_companies, outside=outside)


def settled(written: WrittenFigure | WrittenChange | WrittenNarrative, years: list[int]) -> Step:
    """Turn a step of the model into a step of the app."""
    company = written.company
    if isinstance(written, WrittenNarrative):
        return NarrativeStep(company=company, topic=written.topic, years=years)
    if written.kind == "change":
        years = since_the_year_before(years)
    if written.name in RATIOS:  # a ratio has no parts that could explain its change
        return RatioStep.model_validate({"company": company, "name": written.name, "years": years})
    step = ChangeStep if written.kind == "change" else FactStep
    return step.model_validate({"company": company, "item": written.name, "years": years})


def since_the_year_before(years: Iterable[int]) -> list[int]:
    """A change in one year is the change since the year before."""
    found = set(years)
    return sorted(found if len(found) > 1 else {min(found) - 1, *found})


class Task(BaseModel):
    """A step as it is carried out. It waits until the tasks it needs have a result."""

    id: str
    step: Step
    needs: tuple[str, ...] = ()


def plan_for(
    companies: Sequence[str], years: Sequence[int], report_years: Sequence[int]
) -> type[Draft]:
    """A draft that can only name what the database has.

    The model is held to this schema while it writes, so it cannot invent a company or a year.
    """
    company: Any = Literal[tuple(companies)]

    def limited(step: type[BaseModel], allowed: Sequence[int]) -> Any:
        year: Any = Literal[tuple(sorted(allowed, reverse=True))]
        years: Any = (list[year], Field(min_length=1, max_length=len(allowed)))
        return create_model(
            step.__name__, __base__=step, __doc__=step.__doc__, company=(company, ...), years=years
        )

    step: Any = (
        limited(WrittenFigure, years)
        | limited(WrittenChange, years)
        | limited(WrittenNarrative, report_years)
        | WrittenOutside
    )
    steps: Any = (list[step], Field(max_length=MAX_STEPS))
    return create_model("Draft", __base__=Draft, steps=steps)


def named(question: str, companies: Iterable[str]) -> list[str]:
    """The companies the question names. The model may plan for these only."""
    words = re.findall(r"\w+", question.casefold())
    return [company for company in companies if company.casefold() in words]


def only_names(question: str, companies: Iterable[str]) -> bool:
    """Say whether the input is empty, or nothing but names of companies."""
    return not set(re.findall(r"\w+", question.casefold())) - {c.casefold() for c in companies}


def inputs(step: Step) -> set[tuple[str, Item, int]]:
    """The figures a step needs: company, line and year."""
    match step:
        case RatioStep():
            items = RATIOS[step.name].inputs
        case FactStep() | ChangeStep():
            items = (step.item,)
        case NarrativeStep():
            items = ()
    return {(step.company, item, year) for item in items for year in step.years}


def tidy(steps: Iterable[Step]) -> list[Step]:
    """Sort the years, join steps that differ only in the years, and drop double work.

    A figure that a ratio or a change looks up anyway needs no step of its own.
    """
    joined: dict[tuple[str, ...], Step] = {}
    for step in steps:
        years = set(step.years)
        key = tuple(str(value) for name, value in step.model_dump().items() if name != "years")
        if key in joined:
            years |= set(joined[key].years)
        joined[key] = step.model_copy(update={"years": sorted(years)})
    result = list(joined.values())
    covered = {
        figure for step in result if not isinstance(step, FactStep) for figure in inputs(step)
    }
    return [s for s in result if not (isinstance(s, FactStep) and inputs(s) <= covered)]


def tasks(steps: Sequence[Step]) -> list[Task]:
    """Put the steps in order: look up figures, calculate with them, search the text.

    The figures a calculation needs are added here, each one once.
    """
    needed: defaultdict[tuple[str, Item], set[int]] = defaultdict(set)
    for step in steps:
        if isinstance(step, FactStep):
            needed[step.company, step.item] |= set(step.years)
    for step in steps:
        for company, item, year in sorted(inputs(step)):
            needed[company, item].add(year)

    result: list[Task] = []
    lookup: dict[tuple[str, Item], str] = {}

    def add(step: Step, needs: Iterable[str] = ()) -> str:
        result.append(Task(id=f"s{len(result) + 1}", step=step, needs=tuple(needs)))
        return result[-1].id

    for (company, item), years in needed.items():
        lookup[company, item] = add(FactStep(company=company, item=item, years=sorted(years)))
    for step in steps:
        if isinstance(step, RatioStep | ChangeStep):
            names = {(company, item) for company, item, _ in inputs(step)}
            add(step, (identifier for name, identifier in lookup.items() if name in names))
    for step in steps:
        if isinstance(step, NarrativeStep):
            add(step)
    return result


def not_covered(
    question: str, plan: Plan, companies: Sequence[str], years: Sequence[int]
) -> list[str]:
    """Companies, topics and years the question names and the reports do not have.

    The model names companies and topics. Code ignores those that are not in the question, and
    companies that do have a report. A year only counts if figures are looked up for it: a text of
    2025 can well say something about 2030.
    """
    names = _others(question, plan, companies)
    names += [topic for topic in plan.outside if topic.casefold() in question.casefold()]
    if not plan.steps or any(not isinstance(step, NarrativeStep) for step in plan.steps):
        names += [year for year in _YEAR.findall(question) if int(year) not in years]
    return list(dict.fromkeys(names))


def _others(question: str, plan: Plan, companies: Sequence[str]) -> list[str]:
    known = {company.casefold() for company in companies}
    return [
        name
        for name in plan.other_companies
        if name and name.casefold() in question.casefold() and name.casefold() not in known
    ]


def refusal(
    question: str, plan: Plan, companies: Sequence[str], years: Sequence[int]
) -> Refusal | None:
    """Say why a plan is not carried out, or return None.

    The model cannot plan for a company or a year without a report. If the question names only
    such ones, the model has taken others without saying so, and the plan is refused.
    """
    others = _others(question, plan, companies)
    if others and not named(question, companies):
        return "not_covered"
    asked = {int(year) for year in _YEAR.findall(question)}
    if since := _SINCE.search(question):
        asked |= set(range(int(since[1]), max(years) + 1))
    other_years = bool(asked) and not asked & set(years)
    if plan.steps:
        searches = any(isinstance(step, NarrativeStep) for step in plan.steps)
        return "not_covered" if other_years and not searches else None
    if plan.outside:
        return "off_topic"
    return "not_covered" if other_years or others else "no_question"
