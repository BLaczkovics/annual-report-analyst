"""Everything the language model is told. A change here needs new recordings."""

import json
from collections.abc import Iterator, Mapping, Sequence
from typing import get_args

from analyst.plans import (
    Written,
    WrittenChange,
    WrittenFigure,
    WrittenNarrative,
    WrittenOutside,
)
from analyst.ratios import RATIOS, Ratio
from analyst.types import Figure, Item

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


SYNTHESISE = """\
Answer the question in one or two full sentences that name the company and the year. Use only \
these figures:
{figures}

You do not see the values. Write a reference such as [f1] where the value belongs, and write the \
sentence as if the value stood there, for example: "Inventories of ABC were [f1] in 2020." Never \
type a number yourself, except a year.

Question: {question}"""

AGAIN = """

Your last draft was rejected:
{problems}
Write it again without this mistake."""


def names(words: Sequence[str]) -> str:
    """A, B and C"""
    return " and ".join([", ".join(words[:-1]), words[-1]] if len(words) > 1 else words)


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


def synthesise(question: str, facts: Mapping[str, Figure], problems: Mapping[str, str]) -> str:
    figures = "\n".join(f"[{r}] {f.label}, {f.company}, {f.year}" for r, f in facts.items())
    prompt = SYNTHESISE.format(figures=figures, question=question)
    if problems:
        prompt += AGAIN.format(problems="\n".join(f"- {s} ({p})" for s, p in problems.items()))
    return prompt
