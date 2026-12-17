"""Everything the language model is told. A change here needs new recordings."""

from collections.abc import Mapping, Sequence
from typing import get_args

from analyst.types import Fact, Item

PLAN = """\
You plan how to answer a question about the annual reports of {companies}.
The only data are these lines of the balance sheet, for the years {years}:
{items}

Write one step for each company and line the question needs, with the years it needs.
If the question needs anything else, set "answerable" to false and leave "steps" empty.

Question: {question}"""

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


def plan(question: str, companies: Sequence[str], years: Sequence[int]) -> str:
    return PLAN.format(
        companies=names(companies),
        years=", ".join(map(str, years)),
        items="\n".join(f"- {item}" for item in get_args(Item)),
        question=question,
    )


def synthesise(question: str, facts: Mapping[str, Fact], problems: Mapping[str, str]) -> str:
    figures = "\n".join(f"[{r}] {f.label}, {f.company}, {f.year}" for r, f in facts.items())
    prompt = SYNTHESISE.format(figures=figures, question=question)
    if problems:
        prompt += AGAIN.format(problems="\n".join(f"- {s} ({p})" for s, p in problems.items()))
    return prompt
