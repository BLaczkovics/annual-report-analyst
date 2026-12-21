"""Everything the language model is told. A change here needs new recordings."""

import json
from collections.abc import Iterator, Mapping, Sequence
from typing import Annotated, Any, Literal, cast, get_args

from pydantic import BaseModel, Field, create_model

from analyst.plans import (
    Written,
    WrittenCalculation,
    WrittenChange,
    WrittenFigure,
    WrittenNarrative,
    WrittenOutside,
)
from analyst.ratios import RATIOS, SUMS, Ratio, words
from analyst.statements import name as line_name
from analyst.store import Line
from analyst.types import Change, Figure, Item, Passage

PLAN = """\
You plan how to answer a question about the annual reports of {companies}. You do not answer it.

Kinds of step:
- figure: get one figure, for any of the years {years}. Its name is a line of the financial \
statements: {items}. Or a ratio, which is calculated from these lines automatically: {ratios}. \
Figures are always for the whole group, never for a segment, a product or a country.
- change: work out how a line changed between two years, and which other lines made it change. \
Use it as well for what drove a line, its drivers, or what is behind it.
- calculation: only for two cases. The question itself names several lines and wants them added \
up, subtracted or divided, such as a total of two lines, a share of one line in another, or both \
companies together, and no name above is that result. Or it asks for a line that statements have \
and the list above does not, such as staff costs, goodwill or provisions. One step for all of it. \
If one name above means what is asked, also in other words, use figure. To compare figures \
(which is higher, is one above the other) or for an average, write a figure for each of them.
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
    yield example(
        f"What share of {b}'s current assets are its inventories and cash together?",
        "",
        [],
        WrittenCalculation(
            asks="share of current assets that are inventories and cash", kind="calculation"
        ),
    )
    yield example(
        f"What did {a} earn in {before} once everything was paid?",
        f"in {before}",
        [],
        figure("earn once everything was paid", a, "net_profit", before),
    )
    yield example("Good morning", "", [])
    yield example(
        f"Is now a good time to sell {b} shares?",
        "",
        [],
        WrittenOutside(asks="good time to sell", kind="outside"),
    )


FORMULA = """\
A program adds, subtracts and divides lines of financial statements. You pick the lines for it. \
You do not calculate, and you do not need the values.

{lines}

Fill in, in this order:
- "calculation": what has to be worked out, in words, with every part the question names.
- "results": usually one. If the question asks for the same of each company, one for each. If it \
asks for the companies together, one with the lines of all of them. Result = (sum of "plus" - sum \
of "minus") / sum of "divided_by".
  - Take only what the question names. If one line is the answer, take it alone. Never take a \
total together with its own parts.
  - Every line counts as a positive amount, also a cost or a payment. Put what is taken away in \
"minus". Leave "divided_by" empty unless a share, a percentage or a multiple is asked for.
  - "line": the line that means what the question says, also if the question uses other words. \
If the question gives the words of a line, take exactly that line.
  - "year": {last}, unless the question compares two years within one result. The same result for \
several years is repeated by the program.
- "missing": every part of the question that is none of the lines, such as a segment, a product, \
a country, lease liabilities or a number of people. Never take a similar line in its place. Empty \
if every part is a line.

Examples, for a company with other lines:

Question: What did Alfa spend on software and rent together?
{{"calculation": "software costs plus rent", "results": [{{"plus": [{{"line": "Alfa: Software \
expenses", "year": {last}}}, {{"line": "Alfa: Rental fees", "year": {last}}}], "minus": [], \
"divided_by": []}}], "missing": []}}

Question: How much of Alfa's rent was for its shops in Spain?
{{"calculation": "rent for shops in Spain divided by rent", "results": [{{"plus": [{{"line": \
"Alfa: Rental fees", "year": {last}}}], "minus": [], "divided_by": []}}], "missing": ["rent for \
shops in Spain"]}}

Question: Alfa's software expenses were how many times its rent?
{{"calculation": "software expenses divided by rent", "results": [{{"plus": [{{"line": "Alfa: \
Software expenses", "year": {last}}}], "minus": [], "divided_by": [{{"line": "Alfa: Rental fees", \
"year": {last}}}]}}], "missing": []}}

Question: {question}"""


MOST_FINDINGS = 3  # of one search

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
- "statements": the numbers of the statements that answer the question directly, at most four, or \
none if it only asks for the figures."""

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
        fields["statements"] = (Annotated[list[one], Field(max_length=4)], ...)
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
        "findings": (Annotated[list[finding], Field(min_length=1, max_length=MOST_FINDINGS)], ...),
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


def line_names(lines: Mapping[str, Sequence[Line]]) -> list[str]:
    """Everything that can be picked: the lines, and the sums that have a name of their own."""
    names = [f"{company}: {line.name}" for company, found in lines.items() for line in found]
    return names + [f"{company}: {words(name)}" for company in lines for name in SUMS]


def formula(question: str, lines: Mapping[str, Sequence[Line]], years: Sequence[int]) -> str:
    """The lines of each statement by name, without values."""
    parts = []
    for company, found in lines.items():
        sums = [f"{company}: {words(name)} = {RATIOS[name].formula}" for name in SUMS]
        parts.append(f"{company}, worked out from its lines:\n" + "\n".join(sums))
        for statement in dict.fromkeys(line.statement for line in found):
            own = [f"{company}: {line.name}" for line in found if line.statement == statement]
            parts.append(f"{company}, {statement.replace('_', ' ')}:\n" + "\n".join(own))
    return FORMULA.format(lines="\n\n".join(parts), question=question, last=years[-1])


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
