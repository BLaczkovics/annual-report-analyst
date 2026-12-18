"""The 20 questions of the evaluation, with the answers that were expected beforehand (EV-4, EV-5).

The questions were chosen by a fixed rule (analyst_questions.md). The answers in questions.yaml
were written from the PDFs, before any of the questions was put to the system.
"""

import ast
import re
from collections.abc import Iterator, Sequence
from decimal import Decimal
from pathlib import Path
from typing import Annotated, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

QUESTIONS = Path(__file__).with_name("questions.yaml")

Kind = Literal[
    "number",
    "comparison or ratio",
    "reasons",
    "numbers and reasons",
    "probably not in the reports",
]
RATIOS = (
    "operating_margin", "net_margin", "current_ratio", "liabilities_to_equity",
    "return_on_equity", "growth", "cash_flow_to_profit", "ebitda", "ebitda_margin", "net_debt",
    "net_debt_to_ebitda", "ebitda_to_interest_paid",
)  # fmt: skip
_YEARS = r"( 202[345])+"
Step = Annotated[
    str,
    Field(
        pattern=rf"^(fact (MOL|MVM) [a-z_]+{_YEARS}"
        rf"|ratio (MOL|MVM) ({'|'.join(RATIOS)}){_YEARS}"
        rf"|narrative (MOL|MVM){_YEARS})$"
    ),
]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Figure(Strict):
    """One number of the expected answer, as the report prints it."""

    id: Annotated[str, Field(pattern=r"^[a-z][a-z0-9_]*$")]
    what: str
    value: str
    unit: str
    # statement: a checked figure of the database. text: printed in the commentary or the notes.
    source: Literal["statement", "text", "calculated"]
    places: dict[str, int | list[int]] = {}  # report: PDF page or pages, any of them is right
    line: str | None = None  # label and year in the statement
    year: int | None = None
    formula: str | None = None  # from the ids of other figures of the same question
    needed: bool = True  # false: helps the person who checks, is not scored
    any_of: str | None = None  # of the figures with the same name here, one is enough
    counts_for: list[str] = []  # needed figures that this one stands for, such as a total
    also_on: dict[str, int | list[int]] = {}  # pages of the text that print a statement figure too

    @model_validator(mode="after")
    def complete(self) -> "Figure":
        if (self.source == "calculated") != (self.formula is not None):
            raise ValueError(f"{self.id}: a formula belongs to calculated figures only")
        if (self.source == "calculated") == bool(self.places):
            raise ValueError(f"{self.id}: a figure from a report needs a page, a result has none")
        if (self.source == "statement") != bool(self.line and self.year):
            raise ValueError(f"{self.id}: a statement figure needs its line and year")
        return self

    def where(self, places: dict[str, int | list[int]] | None = None) -> Iterator[tuple[str, int]]:
        for report, pages in (self.places if places is None else places).items():
            for page in pages if isinstance(pages, list) else [pages]:
                yield report, page


class Quote(Strict):
    """Words of a report that the answer rests on."""

    report: str
    page: int
    says: str
    outside_search: bool = False  # the page is not among those the app has read


class Question(Strict):
    number: int  # in analyst_questions.md
    kind: Kind  # as given by the author, even where it turned out to be wrong
    question: str
    in_reports: Literal["yes", "partly", "no"]  # decided from the PDFs
    plans: list[list[Step]] = Field(min_length=1)  # any of them is right; [] means refused
    figures: list[Figure] = []
    evidence: list[Quote] = []
    rubric: dict[Literal[0, 1, 2], str]  # for the explanation, judged by hand (EV-7)
    traps: list[str] = Field(min_length=1)  # each of them costs both points
    note: str = ""

    @model_validator(mode="after")
    def three_levels(self) -> "Question":
        if set(self.rubric) != {0, 1, 2}:
            raise ValueError("the rubric describes 0, 1 and 2 points")
        return self


def load(path: Path = QUESTIONS) -> list[Question]:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    return [Question.model_validate(entry) for entry in data["questions"]]


def number_of(value: str) -> Decimal:
    """The number behind a printed value. Brackets and a leading minus are negative."""
    digits = re.sub(r"[^\d.]", "", value)
    return -Decimal(digits) if value.startswith(("(", "-")) else Decimal(digits)


def printed_forms(figure: Figure) -> list[str]:
    """The value as given, and in HUF billion, as the commentary of both companies prints it."""
    forms = [figure.value]
    if figure.unit == "HUF million" and abs(number_of(figure.value)) >= 1000:
        forms.append(f"{abs(number_of(figure.value)) / 1000:,.1f}")
    return forms


def shown(value: str, text: str) -> bool:
    """Say whether the text holds this number, and not only as a part of a longer one."""
    return bool(re.search(rf"(?<![\d.,]){re.escape(value)}(?!\d|[.,]\d)", text))


def result_of(figure: Figure, figures: Sequence[Figure]) -> Decimal:
    """Work out a calculated figure from the others."""
    known = {other.id: other for other in figures}

    def value(node: ast.expr) -> Decimal:
        match node:
            case ast.Name(id=name) if name in known:
                other = known[name]
                return result_of(other, figures) if other.formula else number_of(other.value)
            case ast.Constant(value=int() as number):
                return Decimal(number)
            case ast.BinOp(left=left, op=ast.Add(), right=right):
                return value(left) + value(right)
            case ast.BinOp(left=left, op=ast.Sub(), right=right):
                return value(left) - value(right)
            case ast.BinOp(left=left, op=ast.Mult(), right=right):
                return value(left) * value(right)
            case ast.BinOp(left=left, op=ast.Div(), right=right):
                return value(left) / value(right)
        raise ValueError(f"{figure.id}: not a formula of known figures: {figure.formula}")

    return value(ast.parse(figure.formula or "", mode="eval").body)


def overview(entries: Sequence[Question]) -> Iterator[str]:
    """All questions with the figures that are scored, for a person to check against the PDFs."""
    yield "| No. | Question | In the reports | Scored figures, with PDF page |"
    yield "|---|---|---|---|"
    for entry in entries:
        figures = []
        for figure in (figure for figure in entry.figures if figure.needed):
            pages = [
                f"{report} p. {page}"
                for report, page in (*figure.where(), *figure.where(figure.also_on))
            ]
            source = ", ".join(pages) or "calculated"
            either = " (one of several)" if figure.any_of else ""
            figures.append(f"{figure.what}: {figure.value} {figure.unit}{either}, {source}")
        answer = "<br>".join(figures) or "none, the answer is that the reports do not say it"
        yield f"| {entry.number} | {entry.question} | {entry.in_reports} | {answer} |"


if __name__ == "__main__":
    print("\n".join(overview(load())))
