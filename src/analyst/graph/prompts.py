"""Everything the language model is told. A change here needs new recordings."""

import json
from collections.abc import Iterator, Mapping, Sequence
from typing import Annotated, Any, Literal, cast, get_args

from pydantic import BaseModel, Field, create_model

from analyst.plans import (
    Written,
    WrittenChange,
    WrittenFigure,
    WrittenNarrative,
    WrittenOutside,
)
from analyst.ratios import RATIOS, Ratio, words
from analyst.statements import name as line_name
from analyst.types import Change, Figure, Item, Passage

PLAN = """\
You plan how to answer a question about the annual reports of {companies}. You do not answer it.

Kinds of step:
- figure: get one figure, for any of the years {years}. Its name is a line of the financial \
statements: {items}. Or a ratio, which is calculated from these lines automatically: {ratios}. \
Figures are always for the whole group, never for a segment, a product or a country.
- change: work out how a line changed between two years, and which other lines made it change. \
Use it as well for what drove a line, its drivers, or what is behind it.
- narrative: search the text of the reports for {report_years}: management's commentary and the \
notes to the accounts. Use it for reasons, risks, events, contracts, segments, and for every \
figure that is not exactly one of the lines or ratios above: a similar line is no answer.
- outside: only for what no annual report holds, such as share prices, advice on buying shares, or \
matters that have nothing to do with the companies.

Fields:
- "period": the words of the question that name years or ask how something developed, or "" if \
there are none; the steps then take {last}, the latest year. The last two years are \
{latest_two}. If the question names more years than there are, use those there are.
- "other_companies": every company the question names that is not {companies_or}. Plan the rest of \
the question without them.
- "steps": one step for each thing the question asks for and each company, with all the years it \
needs. If the question names no company, write the steps for each company. If the input asks for \
nothing, such as a greeting or a question about you, write no steps.
- "asks": the words of the question that ask for this step. Never add a step for something the \
question does not ask for, even if it is related.

Examples:

{examples}

Question: {question}"""


def examples(companies: Sequence[str], years: Sequence[int]) -> Iterator[str]:
    """Questions with the plan the model should write. They are not from any test set."""
    a, b = companies[0], companies[-1]
    last, before = years[-1], years[max(len(years) - 2, 0)]

    def figure(asks: str, company: str, name: Item | Ratio, *when: int) -> Written:
        return WrittenFigure(asks=asks, kind="figure", company=company, name=name, years=[*when])

    def search(asks: str, company: str, topic: str) -> Written:
        return WrittenNarrative(
            asks=asks, kind="narrative", company=company, topic=topic, years=[last]
        )

    def example(question: str, period: str, others: list[str], *steps: Written) -> str:
        plan = {
            "period": period,
            "other_companies": others,
            "steps": [step.model_dump() for step in steps],
        }
        return f"Question: {question}\n{json.dumps(plan)}"

    yield example(f"{a} finance costs", "", [], figure("finance costs", a, "finance_costs", last))
    yield example(
        f"{b}'s long-term and short-term debt in {before}, and its goodwill by country",
        f"in {before}",
        [],
        figure("long-term debt", b, "long_term_debt", before),
        figure("short-term debt", b, "short_term_debt", before),
        search("goodwill by country", b, "goodwill by country").model_copy(
            update={"years": [before]}
        ),
    )
    yield example(
        f"Has the net margin of {a}, {b} and Enel improved?",
        "improved",
        ["Enel"],
        figure("net margin", a, "net_margin", before, last),
        figure("net margin", b, "net_margin", before, last),
    )
    yield example(
        f"Why did {b}'s net profit change in {last}, and who are its shareholders?",
        f"change in {last}",
        [],
        WrittenChange(
            asks="net profit change",
            kind="change",
            company=b,
            name="net_profit",
            years=[before, last],
        ),
        search("why", b, "reasons for the change in net profit"),
        search("shareholders", b, "shareholders"),
    )
    yield example("How high is Enel's debt?", "", ["Enel"])
    yield example("Good morning", "", [])
    yield example(
        f"Is now a good time to sell {b} shares?",
        "",
        [],
        WrittenOutside(asks="good time to sell", kind="outside"),
    )


CHOOSE = """\
A program looked up figures in annual reports to answer a question. You decide how they answer it. \
You do not write the answer, and you do not need the values.

Question: {question}

Figures that were found:
{figures}

Statements about them. All of them are true:
{statements}
{searched}
Fill in, in this order:
- "quantity": the quantity the question asks for, in its own words.
- for every figure: "asked for" if it is this quantity, also under another usual name, or if it is \
needed to compare. "something else" if the question asks for a different quantity: another ratio, \
a part of this amount, or something worked out from it, such as an average or a share.
- "statements": the numbers of the statements that answer the question directly, at most three, or \
none if it only asks for the figures.
- "reply": "yes" or "no" if the question can be answered with yes or no, else "neither"."""

SEARCHED = """
Another part of the program answers this from the text of the reports, so leave it out: {topics}
"""

READ = """\
You answer a question from passages of the annual reports of {company}. Use only what the passages \
say.

{passages}

Question: {question}
Answer only this part of it: {topic}
The rest of the question, such as other companies or figures of the statements, is answered \
elsewhere. Do not mention it.

Fill in, in this order:
- "stated": "yes" if the passages state what is asked about {topic}, "partly" if they state only \
some of it, "no" if they are only about a similar subject.
- "not_stated": what is asked about {topic} but not stated in the passages, in a few words, or "" \
if nothing is missing.
- "findings": one to three things the passages say that come closest to an answer, the most \
important first. For each one:
  - "passage": where it stands.
  - "quote": the whole sentence or table row of the passage that says it, copied exactly.
  - "sentence": the same in one short, clear sentence that names {company}. If the quote is about \
one product, plant, country or segment, say which. Add nothing that the quote does not say, and \
give a reason only if the quote gives it. Copy numbers exactly. Name a unit or a currency only if \
the passage does."""

AGAIN = """

Your last answer had mistakes:
{problems}
Answer again without these mistakes."""


def choice_for(figures: int, statements: int) -> type[BaseModel]:
    """One field for each figure, and only numbers of statements that exist."""
    fields: Any = {"quantity": (str, ...)}
    for number in range(1, figures + 1):
        fields[f"figure_{number}"] = (Literal["asked for", "something else"], ...)
    if statements:
        one: Any = Literal[tuple(range(1, statements + 1))]
        fields["statements"] = (Annotated[list[one], Field(max_length=3)], ...)
    fields["reply"] = (Literal["yes", "no", "neither"], ...)
    return cast(type[BaseModel], create_model("Choice", **fields))


def reading_for(passages: int) -> type[BaseModel]:
    """The judgement comes first: after writing three sentences, the model always says "yes"."""
    places: Any = Literal[tuple(f"passage_{number}" for number in range(1, passages + 1))]
    finding: Any = create_model(
        "Finding", passage=(places, ...), quote=(str, ...), sentence=(str, ...)
    )
    fields: Any = {
        "stated": (Literal["yes", "partly", "no"], ...),
        "not_stated": (str, ...),
        "findings": (Annotated[list[finding], Field(min_length=1, max_length=3)], ...),
    }
    return cast(type[BaseModel], create_model("Reading", **fields))


def names(parts: Sequence[str]) -> str:
    """A, B and C"""
    return " and ".join([", ".join(parts[:-1]), parts[-1]] if len(parts) > 1 else parts)


def plan(
    question: str, companies: Sequence[str], years: Sequence[int], report_years: Sequence[int]
) -> str:
    return PLAN.format(
        companies=names(companies),
        companies_or=" or ".join(companies),
        years=names([str(year) for year in years]),
        report_years=names([str(year) for year in report_years]),
        latest_two=names([str(year) for year in years[-2:]]),
        last=years[-1],
        items=", ".join(get_args(Item)),
        ratios=", ".join(f"{name} ({ratio.meaning})" for name, ratio in RATIOS.items()),
        examples="\n\n".join(examples(companies, years)),
        question=question,
    )


def choose(
    question: str, figures: Sequence[Figure], statements: Sequence[str], topics: Sequence[str]
) -> str:
    meanings = {words(name): ratio.meaning for name, ratio in RATIOS.items()}
    lines = []
    for number, figure in enumerate(figures, 1):
        name = line_name(figure)
        meaning = f" ({meanings[name]})" if name in meanings else ""
        change = "change in " if isinstance(figure, Change) else ""
        lines.append(f"figure_{number}: {figure.company}, {change}{name}{meaning}, {figure.year}")
    return CHOOSE.format(
        question=question,
        figures="\n".join(lines),
        statements="\n".join(f"{n}. {s}" for n, s in enumerate(statements, 1)) or "none",
        searched=SEARCHED.format(topics="; ".join(topics)) if topics else "",
    )


def read(
    question: str,
    topic: str,
    company: str,
    passages: Sequence[Passage],
    problems: Mapping[str, str],
) -> str:
    texts = [
        f"passage_{number} ({p.report}, {p.section}):\n{p.text}"
        for number, p in enumerate(passages, 1)
    ]
    prompt = READ.format(
        question=question, topic=topic, company=company, passages="\n\n".join(texts)
    )
    if problems:
        prompt += AGAIN.format(problems="\n".join(f"- {s} ({p})" for s, p in problems.items()))
    return prompt
