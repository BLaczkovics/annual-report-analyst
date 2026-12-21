"""Score answers to the 20 questions: figures and pages by code, explanations by hand (EV-7).

    python -m evaluation.score

The folder results/ holds answers.jsonl, written by evaluation.answers, and points.yaml with the
points for the explanations. Both systems are read in the same way, from the text of the answer
alone. What the app knows beside its text does not count, because a reader does not see it.
"""

import re
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from evaluation.questions import Figure, Question, number_of, result_of

SCALES = {
    "thousand": 10**3,
    "million": 10**6,
    "mn": 10**6,
    "m": 10**6,
    "billion": 10**9,
    "bn": 10**9,
}
CURRENCIES = {"huf": "HUF", "ft": "HUF", "usd": "USD", "$": "USD", "eur": "EUR", "€": "EUR"}

_REPORT = re.compile(r"(MOL|MVM)(?: Group)?(?:'s)? annual report (20\d\d)", re.I)
_PAGES = re.compile(
    r"\b(?:pages?|pp?\.)\s*(\d+(?:(?:\s*,\s*(?:and\s+)?|\s+and\s+|\s*[-\u2013]\s*)\d+)*)", re.I
)
_CITED = re.compile(rf"{_REPORT.pattern}|{_PAGES.pattern}", re.I)
_NUMBER = re.compile(
    r"(?:(?P<before>HUF|Ft|USD|EUR|[$€])\s?)?(?P<sign>[-\u2212\u2013+(]?)(?<![\d.,])"
    r"(?P<digits>\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)(?![\d]|[.,]\d)\)?"
    r"(?:\s?(?P<percent>%|percent\b)|\s(?P<scale>thousand|million|mn|m|billion|bn)\b)?"
    r"(?:\s(?P<after>HUF|Ft|USD|EUR)\b)?",
    re.I,
)
FEWEST_DIGITS = 3  # 506 billion still says what 506,066 million is, 0.5 trillion does not


@dataclass(frozen=True)
class Number:
    """A number of an answer, without its sign: "fell by 5" and "-5" say the same."""

    value: Decimal
    places: int  # behind the point
    scale: int | None  # as the word behind the number says it
    currency: str | None
    percent: bool

    @property
    def digits(self) -> int:
        return len(str(self.value).replace(".", "").lstrip("0"))


def numbers(text: str) -> list[Number]:
    """Every number of an answer except pages and the years of reports."""
    found = []
    for match in _NUMBER.finditer(_CITED.sub(" ; ", text)):
        digits = match["digits"].replace(",", "")
        currency = match["before"] or match["after"]
        found.append(
            Number(
                value=Decimal(digits),
                places=len(digits.partition(".")[2]),
                scale=SCALES[match["scale"].lower()] if match["scale"] else None,
                currency=CURRENCIES[currency.lower()] if currency else None,
                percent=bool(match["percent"]),
            )
        )
    return found


def citations(text: str) -> set[tuple[str, int]]:
    """Every page an answer names, as ("mol-2025", 254). A page belongs to the last report named."""
    found, report = set(), None
    for match in _CITED.finditer(text):
        if match[1]:
            report = f"{match[1].lower()}-{match[2]}"
        elif report:
            numbers_ = [int(number) for number in re.findall(r"\d+", match[3])]
            if len(numbers_) == 2 and re.search(r"\d\s*[-\u2013]\s*\d", match[3]):
                numbers_ = [*range(numbers_[0], numbers_[1] + 1)]
            found |= {(report, number) for number in numbers_}
    return found


def is_same(number: Number, figure: Figure, figures: Sequence[Figure]) -> bool:
    """Say whether a number of the answer is the expected figure, maybe rounded.

    A calculated ratio needs the digits of the expected value. An amount needs three digits, or all
    the report prints, and must not name another currency or scale.
    """
    exact = abs(result_of(figure, figures) if figure.formula else number_of(figure.value))
    money = re.fullmatch(r"(HUF|USD|EUR) (million|billion)", figure.unit)
    if money:
        if number.percent or number.currency not in (None, money[1]):
            return False
        own = SCALES[money[2]]
        if number.scale is None and number.currency is None and exact < 1000:
            return False  # "84" alone can be anything
        exact = exact * own / (number.scale or own)
    elif number.percent != (figure.unit == "%") or (number.currency and "/" not in figure.unit):
        return False
    printed = len(figure.value.partition(".")[2].rstrip(")%"))
    if not money and number.places < printed:
        return False
    if number.value != exact.quantize(Decimal(1).scaleb(-number.places), ROUND_HALF_UP):
        return False
    return not money or number.digits >= FEWEST_DIGITS or number.value == exact


@dataclass(frozen=True)
class Found:
    """What an answer holds of the figures that are scored."""

    needed: dict[str, bool]  # figure, or group of which one is enough: is it there
    pages: dict[str, bool]  # the same, with one of its pages

    @property
    def right(self) -> int:
        return sum(self.needed.values())

    @property
    def right_pages(self) -> int:
        return sum(self.pages.values())


def places(figure: Figure, figures: Sequence[Figure]) -> Iterator[tuple[str, int]]:
    """The pages that prove a figure. For a calculated one, those of what it is calculated from."""
    yield from figure.where()
    yield from figure.where(figure.also_on)
    names = set(re.findall(r"[a-z_]\w*", figure.formula or ""))
    for other in figures:
        if other.id in names:
            yield from places(other, figures)


def find(question: Question, answer: str) -> Found:
    """Look for every figure that is scored, and for its page."""
    given, cited = numbers(answer), citations(answer)
    needed: dict[str, bool] = {}
    pages: dict[str, bool] = {}
    names = {figure.id: figure.any_of or figure.id for figure in question.figures if figure.needed}
    for name in names.values():
        needed[name] = pages[name] = False
    for figure in question.figures:
        stands_for = [names[figure.id]] if figure.needed else [names[i] for i in figure.counts_for]
        if stands_for and any(is_same(number, figure, question.figures) for number in given):
            is_cited = not cited.isdisjoint(places(figure, question.figures))
            for name in stands_for:
                needed[name] = True
                pages[name] = pages[name] or is_cited
    return Found(needed, pages)
