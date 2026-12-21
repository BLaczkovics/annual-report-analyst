"""Plans: what the model may write, and what code makes of it. No model is involved here."""

import re
from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, create_model

from analyst.ratios import RATIOS, Ratio, words
from analyst.types import Item, Sign

MAX_STEPS = 14
MAX_YEARS = 5

Refusal = Literal["no_question", "no_company", "off_topic", "not_covered", "no_plan"]


class FactStep(BaseModel):
    """Look up one line of the statements."""

    kind: Literal["fact"] = "fact"
    company: str
    item: str  # an Item, or the label of a line that has no name in the app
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
    item: str
    years: list[int] = Field(min_length=1)


class Term(BaseModel):
    """A line in a calculation that the question describes itself."""

    model_config = ConfigDict(frozen=True)

    company: str
    item: str
    year: int
    sign: Sign


class CalculationStep(BaseModel):
    """Add, subtract or divide lines, also of several companies or years."""

    kind: Literal["calculation"] = "calculation"
    company: str  # all of them, such as "MOL and MVM"
    terms: tuple[Term, ...]
    not_named: tuple[str, ...] = ()  # lines that the question has no word for
    years: list[int] = Field(min_length=1)


class NarrativeStep(BaseModel):
    """Search the text of the reports."""

    kind: Literal["narrative"] = "narrative"
    company: str
    topic: str
    years: list[int] = Field(min_length=1)


Step = FactStep | RatioStep | ChangeStep | CalculationStep | NarrativeStep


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


class WrittenCalculation(Written):
    """Lines the app has no name for, or a result of lines. They are picked in a second call."""

    kind: Literal["calculation"]


class WrittenOutside(Written):
    """For what annual reports never hold."""

    kind: Literal["outside"]


class Draft(BaseModel):
    """A plan as the model writes it, in this order of the fields."""

    period: str  # the words of the question that name years; empty if there are none
    other_companies: list[str]  # named in the question, but without a report
    steps: list[
        WrittenFigure | WrittenChange | WrittenCalculation | WrittenNarrative | WrittenOutside
    ] = Field(max_length=MAX_STEPS)


class WrittenLine(BaseModel):
    line: str  # "MOL: Net sales"
    year: int


class WrittenResult(BaseModel):
    """(plus - minus) / divided_by"""

    plus: list[WrittenLine] = Field(min_length=1, max_length=6)
    minus: list[WrittenLine] = Field(max_length=4)
    divided_by: list[WrittenLine] = Field(max_length=3)


class Formula(BaseModel):
    """Which lines the model picks for a calculation. It never sees a value."""

    calculation: str  # what is asked for in words, so that the model thinks before it picks
    results: list[WrittenResult] = Field(max_length=4)
    missing: list[str] = Field(max_length=4)  # parts that no line gives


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
        | WrittenCalculation
        | limited(WrittenNarrative, report_years)
        | WrittenOutside
    )
    steps: Any = (list[step], Field(max_length=MAX_STEPS))
    return create_model("Draft", __base__=Draft, steps=steps)


def formula_for(lines: Sequence[str], years: Sequence[int]) -> type[Formula]:
    """A formula that can only name lines the statements have."""
    name: Any = Literal[tuple(lines)]
    year: Any = Literal[tuple(sorted(years, reverse=True))]
    line: Any = create_model("Line", line=(name, ...), year=(year, ...))
    result: Any = create_model(
        "Result",
        plus=(list[line], Field(min_length=1, max_length=6)),
        minus=(list[line], Field(max_length=4)),
        divided_by=(list[line], Field(max_length=3)),
    )
    results: Any = (list[result], Field(max_length=4))
    return create_model("Formula", __base__=Formula, results=results)


def in_words(terms: Sequence[Term]) -> str:
    """The calculation as people write it. Companies and years only if there are several."""
    companies, years = {t.company for t in terms}, {t.year for t in terms}

    def named(term: Term) -> str:
        owner = f"{term.company}'s " if len(companies) > 1 else ""
        return f"{owner}{words(term.item)}{f' {term.year}' if len(years) > 1 else ''}"

    def side(signs: Mapping[str, str]) -> str:
        own = [(signs[t.sign], named(t)) for t in terms if t.sign in signs]
        return "".join(f" {sign} {name}" if n else name for n, (sign, name) in enumerate(own))

    sides = [side({"+": "+", "-": "-"}), side({"/": "+", "/-": "-"})]
    if not sides[1]:
        return sides[0]
    return " / ".join(f"({text})" if re.search(" [+-] ", text) else text for text in sides)


def inputs(step: Step) -> set[tuple[str, str, int]]:
    """The figures a step needs: company, line and year."""
    items: tuple[str, ...]
    match step:
        case CalculationStep():
            return {(term.company, term.item, term.year) for term in step.terms}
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
    needed: defaultdict[tuple[str, str], set[int]] = defaultdict(set)
    for step in steps:
        for company, item, year in sorted(inputs(step)):
            needed[company, item].add(year)

    result: list[Task] = []
    lookup: dict[tuple[str, str], str] = {}

    def add(step: Step, needs: Iterable[str] = ()) -> str:
        result.append(Task(id=f"s{len(result) + 1}", step=step, needs=tuple(needs)))
        return result[-1].id

    for (company, item), years in needed.items():
        lookup[company, item] = add(FactStep(company=company, item=item, years=sorted(years)))
    for step in steps:
        if isinstance(step, RatioStep | ChangeStep | CalculationStep):
            names = {(company, item) for company, item, _ in inputs(step)}
            add(step, (identifier for name, identifier in lookup.items() if name in names))
    topics: defaultdict[tuple[str, tuple[int, ...]], dict[str, None]] = defaultdict(dict)
    for step in steps:
        if isinstance(step, NarrativeStep):
            topics[step.company, tuple(step.years)][step.topic] = None
    for (company, searched), wanted in topics.items():
        add(NarrativeStep(company=company, topic="; ".join(wanted), years=list(searched)))
    return result
