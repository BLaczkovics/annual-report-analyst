"""Plans: what the model may write, and what code makes of it. No model is involved here."""

from collections import defaultdict
from collections.abc import Iterable, Sequence
from typing import Any, Literal

from pydantic import BaseModel, Field, create_model

from analyst.ratios import RATIOS, Ratio
from analyst.types import Item

MAX_STEPS = 14
MAX_YEARS = 5

Refusal = Literal["no_question", "no_company", "off_topic", "not_covered", "no_plan"]


class FactStep(BaseModel):
    """Look up one line of the statements."""

    kind: Literal["fact"] = "fact"
    company: str
    item: Item
    years: list[int] = Field(min_length=1)


class RatioStep(BaseModel):
    """Calculate a ratio from lines of the statements, or how it changed between years."""

    kind: Literal["ratio"] = "ratio"
    company: str
    name: Ratio
    years: list[int] = Field(min_length=1)
    change: bool = False


class ChangeStep(BaseModel):
    """Work out how a line changed between years, and which other lines made it change."""

    kind: Literal["change"] = "change"
    company: str
    item: Item
    years: list[int] = Field(min_length=1)


class NarrativeStep(BaseModel):
    """Search the text of the reports."""

    kind: Literal["narrative"] = "narrative"
    company: str
    topic: str
    years: list[int] = Field(min_length=1)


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
    """A plan as the app uses it."""

    steps: list[Step] = []
    not_covered: list[str] = []  # named in the question, but not in the reports
    refusal: Refusal | None = None  # why nothing is looked up
    full: bool = False  # no room for a further step, so the question may ask for more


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
        years: Any = (list[year], Field(min_length=1, max_length=min(len(allowed), MAX_YEARS)))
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
    """Sort the years, and join steps that differ only in the years.

    A figure that a ratio or a change uses as well stays: they give it as a source only, and the
    question asks for the figure itself.
    """
    joined: dict[tuple[str, ...], Step] = {}
    for step in steps:
        years = set(step.years)
        key = tuple(map(str, step.model_dump(exclude={"years"}).values()))
        if key in joined:
            years |= set(joined[key].years)
        joined[key] = step.model_copy(update={"years": sorted(years)})
    return list(joined.values())


def tasks(steps: Sequence[Step]) -> list[Task]:
    """Put the steps in order: look up figures, calculate with them, search the text.

    The figures a calculation needs are added here, each one once. Several topics in the same
    reports become one search, because each search costs two calls of the model.
    """
    needed: defaultdict[tuple[str, Item], set[int]] = defaultdict(set)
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
    topics: defaultdict[tuple[str, tuple[int, ...]], dict[str, None]] = defaultdict(dict)
    for step in steps:
        if isinstance(step, NarrativeStep):
            topics[step.company, tuple(step.years)][step.topic] = None
    for (company, searched), wanted in topics.items():
        add(NarrativeStep(company=company, topic="; ".join(wanted), years=list(searched)))
    return result
