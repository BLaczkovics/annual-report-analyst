"""Score answers to the 20 questions: figures and pages by code, explanations by hand (EV-7).

    python -m evaluation.score

The folder results/ holds answers.jsonl, written by evaluation.answers, and points.yaml with the
points for the explanations. Both systems are read in the same way, from the text of the answer
alone. What the app knows beside its text does not count, because a reader does not see it.
"""

import json
import re
import sys
from collections.abc import Callable, Iterable, Iterator, Sequence
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from statistics import median
from typing import Literal, get_args

import yaml
from pydantic import Field

from evaluation.questions import Figure, Question, Strict, load, number_of, result_of

RESULTS = Path(__file__).with_name("results")
SYSTEMS = ("agent", "baseline")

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
    """A number of an answer. A missing minus is no error: "fell by 5" and "-5" say the same."""

    value: Decimal
    places: int  # behind the point
    scale: int | None  # as the word behind the number says it
    currency: str | None
    percent: bool
    plus: bool = False  # written out, which is wrong for a figure the report prints with a minus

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
                plus=match["sign"] == "+",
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
    signed = result_of(figure, figures) if figure.formula else number_of(figure.value)
    if number.plus and signed < 0:
        return False
    exact = abs(signed)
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


class Points(Strict):
    """What one explanation got by hand and why, and what three judges gave as a cross-check."""

    system: str
    run: int
    question: int
    points: int
    reason: str
    judges: tuple[int, int, int]

    @property
    def middle(self) -> int:
        """Of the judges. It is shown beside the points and does not count."""
        return sorted(self.judges)[1]


Cause = Literal[
    "search", "dropped", "writing", "rejected", "plan", "definition", "by design", "not read"
]


class Failure(Strict):
    """What an answer lacks and why, as explained in failures.yaml."""

    system: str
    question: int
    causes: list[Cause] = Field(min_length=1)
    what: str
    untrue: str = ""  # a statement the reports contradict or do not hold


@dataclass(frozen=True)
class Score:
    system: str
    run: int
    question: Question
    found: Found
    points: int | None  # None until somebody has scored the answer
    seconds: float

    @property
    def marks(self) -> tuple[int, int, int | None]:
        return self.found.right, self.found.right_pages, self.points

    @property
    def is_right(self) -> bool:
        """Every figure with a page that proves it, and the full points."""
        needed = len(self.found.needed)
        return self.marks == (needed, needed, 2)


def score(answers: Iterable[dict[str, object]], points: Iterable[Points]) -> list[Score]:
    """Score every answer. A run in which a model was loaded again does not count."""
    questions = {question.number: question for question in load()}
    given = {(p.system, p.run, p.question): p.points for p in points}
    scores = []
    for entry in answers:
        system, run, number = (
            str(entry["system"]),
            int(str(entry["run"])),
            int(str(entry["question"])),
        )
        if entry["loaded_again"]:
            raise ValueError(f"{system}, run {run}, question {number}: a model was loaded again")
        question = questions[number]
        found = find(question, str(entry["answer"]))
        read = given.get((system, run, number))
        scores.append(Score(system, run, question, found, read, float(str(entry["seconds"]))))
    return scores


def spread(values: Sequence[int]) -> str:
    """The result of the runs as a range: "12" or "11 to 13"."""
    low, high = min(values), max(values)
    return str(low) if low == high else f"{low} to {high}"


def changed(scores: Sequence[Score], system: str) -> list[int]:
    """The questions whose score is not the same in every run."""
    marks: dict[int, set[tuple[int, int, int | None]]] = {}
    for one in scores:
        if one.system == system:
            marks.setdefault(one.question.number, set()).add(one.marks)
    return [number for number, found in marks.items() if len(found) > 1]


def _row(name: str, most: int, scores: Sequence[Score], count: Callable[[Score], int]) -> str:
    cells = [name, str(most)]
    for system in SYSTEMS:
        runs: dict[int, int] = {}
        for one in scores:
            if one.system == system:
                runs[one.run] = runs.get(one.run, 0) + count(one)
        cells.append(spread([*runs.values()]) if runs else "")
    return f"| {' | '.join(cells)} |"


def _rows(scores: Sequence[Score]) -> Iterator[str]:
    questions = {one.question.number: one for one in scores}.values()
    figures = sum(len(one.found.needed) for one in questions)
    yield "| | Possible | Agent | Baseline |\n|---|--:|--:|--:|"
    yield _row("Figures", figures, scores, lambda one: one.found.right)
    yield _row(
        "Figures with a page that proves them", figures, scores, lambda s: s.found.right_pages
    )
    yield _row("Points for the explanation", 2 * len(questions), scores, lambda s: s.points or 0)
    yield _row("Answers right in all three", len(questions), scores, lambda one: one.is_right)


def report(scores: Sequence[Score]) -> Iterator[str]:
    """Both systems side by side: all questions, each kind, the times, and every question."""
    unread = sum(one.points is None for one in scores)
    if unread:
        yield f"{unread} of {len(scores)} explanations have no points yet and count as 0 here.\n"
    yield "Counts for one run. A range means that the three runs differ.\n"
    yield from _rows(scores)
    for kind in dict.fromkeys(one.question.kind for one in scores):
        of_kind = [one for one in scores if one.question.kind == kind]
        yield f"\n**{kind[0].upper()}{kind[1:]}**\n"
        yield from _rows(of_kind)
    yield "\n**Seconds for an answer**\n\n| | Median | Longest |\n|---|--:|--:|"
    for system in SYSTEMS:
        times = [one.seconds for one in scores if one.system == system]
        if times:
            yield f"| {system} | {median(times):.1f} | {max(times):.1f} |"
    yield "\n**Every question**: figures, pages, points in each run\n"
    yield "| No. | Figures needed | Agent | Baseline |\n|--:|--:|---|---|"
    for number in dict.fromkeys(one.question.number for one in scores):
        cells = []
        for system in SYSTEMS:
            runs = [s for s in scores if (s.system, s.question.number) == (system, number)]
            marks = [" ".join("?" if m is None else str(m) for m in one.marks) for one in runs]
            cells.append(" / ".join(marks))
        needed = next(len(s.found.needed) for s in scores if s.question.number == number)
        yield f"| {number} | {needed} | {' | '.join(cells)} |"
    yield ""
    for system in SYSTEMS:
        numbers_ = ", ".join(map(str, changed(scores, system))) or "none"
        yield f"Questions whose score changes between runs, {system}: {numbers_}"


def why(failures: Sequence[Failure]) -> Iterator[str]:
    """How many questions each cause touches, the false statements, and every failure."""
    yield "\n**Causes**, by the number of questions they touch\n"
    yield "| | Agent | Baseline |\n|---|--:|--:|"
    for cause in get_args(Cause):
        counts = [
            sum(cause in one.causes for one in failures if one.system == system)
            for system in SYSTEMS
        ]
        yield f"| {cause} | {counts[0]} | {counts[1]} |"
    wrong = [sum(bool(f.untrue) for f in failures if f.system == system) for system in SYSTEMS]
    yield f"\nQuestions with a false statement: agent {wrong[0]}, baseline {wrong[1]}\n"
    yield "| No. | System | Causes | What is missing | What is false |\n|--:|---|---|---|---|"
    for one in failures:
        causes = ", ".join(one.causes)
        yield f"| {one.question} | {one.system} | {causes} | {one.what} | {one.untrue} |"


def compared(points: Sequence[Points]) -> Iterator[str]:
    """The points given by hand beside those of the judges, and where they differ."""
    first = {(p.question, p.system, p.reason): p for p in points}.values()  # same text, one entry
    sums = [
        [sum(getattr(p, name) for p in points if p.system == system) / 3 for system in SYSTEMS]
        for name in ("points", "middle")
    ]
    yield "\n**Points by hand and by the judges**\n\n| | Agent | Baseline |\n|---|--:|--:|"
    yield f"| By hand, these count | {sums[0][0]:g} | {sums[0][1]:g} |"
    yield f"| Judges, the middle of three | {sums[1][0]:g} | {sums[1][1]:g} |"
    other = [p for p in first if p.points != p.middle]
    yield f"\nThe same for {len(first) - len(other)} of {len(first)} different answers. Not for:\n"
    yield "| No. | System | By hand | Judges |\n|--:|---|--:|--:|"
    for p in other:
        yield f"| {p.question} | {p.system} | {p.points} | {p.middle} |"


def unexplained(scores: Iterable[Score], failures: Iterable[Failure]) -> set[tuple[str, int]]:
    """Answers that are not fully right and have no cause."""
    known = {(one.system, one.question) for one in failures}
    return {(s.system, s.question.number) for s in scores if not s.is_right} - known


def read_points() -> list[Points]:
    data = yaml.safe_load((RESULTS / "points.yaml").read_text("utf-8"))
    return [Points.model_validate(entry) for entry in data["points"]]


def read_failures() -> list[Failure]:
    data = yaml.safe_load((RESULTS / "failures.yaml").read_text("utf-8"))
    return [Failure.model_validate(entry) for entry in data["failures"]]


def main() -> int:
    lines = (RESULTS / "answers.jsonl").read_text("utf-8").splitlines()
    points = read_points()
    scores = score(map(json.loads, lines), points)
    print("\n".join([*report(scores), *compared(points), *why(read_failures())]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
