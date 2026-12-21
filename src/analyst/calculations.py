"""From the lines a model picked for a calculation to the steps that carry it out. No model here.

The model reads a question in any words, but it also picks lines that have nothing to do with it.
A wrong sum looks as sure as a right one, so code only accepts lines that fit the question.
"""

import re
from collections.abc import Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from itertools import combinations
from typing import get_args

from analyst import question as read
from analyst.claims import names, names_no_line, places
from analyst.plans import (
    CalculationStep,
    ChangeStep,
    FactStep,
    Formula,
    RatioStep,
    Step,
    Term,
    WrittenLine,
    WrittenResult,
)
from analyst.ratios import RATIOS, SUMS, words
from analyst.types import Item, Sign
from analyst.wording import stems

_SUMS = {words(name): RATIOS[name] for name in SUMS}

# Everyday words for a line, by their stems
_GROUPS = (
    {"staff", "emplo", "perso", "wages", "salar", "worke", "peopl"},
    {"suppl", "payab", "owe", "owed", "owes"},
    {"custo", "recei", "clien"},
    {"stock", "inven"},
    {"loan", "debt", "borro", "bond", "lend"},
    {"plant", "prope", "equip", "facto", "fixed"},
    {"sales", "reven", "turno"},
    {"capit", "capex", "inves"},
    {"cash", "bank"},
    {"depre", "amort", "wear"},
    {"inter", "finan"},
    {"profi", "earni", "earne", "incom"},
)
# They say how to calculate, or stand in too many lines to point at one.
_NO_NAME = stems(
    "less plus minus together combined sum added both difference cost value figure level size"
) | {"non", "net", "own", "paid", "payme"}
_WEAK = {"other", "curre"}


@dataclass(frozen=True)
class Lines:
    """What the statements of the companies have, without values."""

    keys: Mapping[str, Mapping[str, str]] = field(default_factory=dict)  # name as printed -> key
    parts: Mapping[str, Mapping[str, frozenset[str]]] = field(default_factory=dict)  # of totals


@dataclass(frozen=True)
class _Picked:
    """One line or known sum as the model picked it."""

    name: str
    terms: tuple[Term, ...]  # several for a sum such as "free cash flow"
    is_named: bool  # the question has a word for it


def known_line(company: str, topic: str, lines: Lines) -> str | None:
    """The line of the statements or the ratio a search is about, under any of its usual names.

    Only if the topic is the name and nothing else: "revenue by country" is not in a statement.
    """
    wanted = _bare(topic, company)
    for printed, key in lines.keys.get(company, {}).items():
        if wanted in {_bare(name, company) for name in (printed, *names(words(key)))}:
            return key
    for ratio in RATIOS:
        if wanted in {_bare(name, company) for name in names(words(ratio))}:
            return ratio
    return None


def _bare(name: str, company: str) -> str:
    """Without the company, years and small words, which a topic can have around a name."""
    found = re.findall(r"[^\W\d_]+", re.sub(rf"\b{re.escape(company)}\b", " ", name).casefold())
    small = {"s", "the", "in", "of", "for", "at", "and", "its", "total", "year", "end", "amount"}
    has_total = found[:1] == ["total"]
    return " ".join([*(["total"] if has_total else []), *(w for w in found if w not in small)])


def _meaning(text: str) -> set[str]:
    """The words of a text, with one word for everything that means the same."""
    found = {next((min(g) for g in _GROUPS if stem in g), stem) for stem in stems(text)}
    return found - _NO_NAME


def _names(name: str, key: str) -> set[str]:
    return _meaning(" ".join([name, *names(words(key))]))


def named_in(text: str, company: str, lines: Lines) -> list[str]:
    """The lines and ratios that a text names with one of their usual names, the longest first."""
    known = [key for key in lines.keys.get(company, {}).values() if key in get_args(Item)]
    spans = [
        (found.start(), found.end(), key)
        for key in [*known, *RATIOS]
        for found in places(names(words(key)), text)
    ]
    kept: list[tuple[int, int, str]] = []
    for start, end, key in sorted(spans, key=lambda one: one[0] - one[1]):
        if all(end <= other[0] or start >= other[1] for other in kept):
            kept.append((start, end, key))
    return [key for _, _, key in sorted(kept)]


def covers(formula: Formula, topic: str, companies: Sequence[str], lines: Lines) -> bool:
    """Say whether the lines that were picked are all that a text is about."""
    known: set[str] = set(_WEAK)
    for one in (line for result in formula.results for line in _all(result)):
        company, name = one.line.split(": ", 1)
        known |= _names(name, lines.keys[company].get(name, name))
    return _meaning(re.sub("|".join(map(re.escape, companies)), " ", topic)) <= known


def _all(result: WrittenResult) -> list[WrittenLine]:
    return [*result.plus, *result.minus, *result.divided_by]


def missing(formula: Formula, companies: Sequence[str], lines: Lines) -> list[str]:
    """Without the parts the model called missing although it picked their lines."""
    return [part for part in formula.missing if not covers(formula, part, companies, lines)]


def steps(
    question: str,
    formula: Formula,
    direction: bool,
    asked: read.Years,
    figure_years: Sequence[int],
    latest: Mapping[str, int],
    lines: Lines,
) -> Iterator[Step]:
    """The lines that were picked, as steps. Nothing is calculated if a part is no line."""
    is_whole = not missing(formula, [*lines.keys], lines)
    for written in formula.results:
        picked = _picked(question, written, lines)
        terms = [term for one in picked for term in one.terms]
        periods = _periods(terms, direction, asked, figure_years, latest)
        if not is_whole:  # the others stand in for what is missing
            terms = [term for one in picked if one.is_named for term in one.terms]
        strange = [one.name for one in picked if not one.is_named]
        fits = len(strange) <= 1 and len(strange) < len(picked) and not _overlap(terms, lines)
        calculates = read.asks_to_calculate(question) and not names_no_line(question)
        single = not strange and (_cancels(terms) or not calculates)
        for years in periods:
            if len(terms) == 1 or not is_whole or single:
                for term in terms:
                    yield line(term.company, term.item, years or [term.year], False)
            elif fits and calculates:
                yield from _calculation(terms, years, strange)


def _picked(question: str, written: WrittenResult, lines: Lines) -> list[_Picked]:
    asked, found = _meaning(question), []
    sides: tuple[tuple[Sign, list[WrittenLine]], ...] = (
        ("+", written.plus),
        ("-", written.minus),
        ("/", written.divided_by),
    )
    for sign, chosen in sides:
        for one in chosen:
            company, name = one.line.split(": ", 1)
            name = _closer(question, name, lines.keys[company])
            key = lines.keys[company].get(name, name)
            signs: dict[str, Sign] = {key: sign}
            if known := _SUMS.get(name):  # as the lines it is made of
                turned: dict[Sign, Sign] = {"+": "-", "-": "+", "/": "/-"}
                signs = dict.fromkeys(known.plus, sign)
                signs |= dict.fromkeys(known.minus, turned[sign])
            terms = tuple(
                Term(company=company, item=item, year=one.year, sign=own)
                for item, own in signs.items()
            )
            own_words = _names(name, key)
            is_named = bool((own_words - _WEAK or own_words) & asked)
            found.append(_Picked(name, terms, is_named))
    return found


def _closer(question: str, picked: str, known: Iterable[str]) -> str:
    """The line that has all its words in the question, if the picked one has others as well.

    For "other assets" the model took "Other current financial assets" in place of "Other current
    assets".
    """
    asked, own = _words(question), _words(picked)
    if own <= asked or picked in _SUMS:
        return picked
    better = [name for name in known if _words(name) < own and _words(name) <= asked]
    return max(better, key=lambda name: len(_words(name)), default=picked)


def _words(text: str) -> set[str]:
    """The words as they stand there, with "non-current" as one and without "total"."""
    found = re.findall(r"non-\w+|[^\W\d_]+", re.sub(r"['’]s\b", "", text).casefold())  # noqa: RUF001
    return {word for word in found if word != "total"}


def _cancels(terms: Iterable[Term]) -> bool:
    """A line that is added and taken away again."""
    places = [(term.company, term.item, term.year) for term in terms]
    return len(places) > len(set(places))


def _overlap(terms: Sequence[Term], lines: Lines) -> bool:
    """A total beside one of its own parts, or a line twice, would count something twice."""
    for one, other in combinations(terms, 2):
        same = (one.company, one.year, one.sign) == (other.company, other.year, other.sign)
        parts = lines.parts.get(one.company, {})
        if same and (
            one.item == other.item
            or one.item in parts.get(other.item, ())
            or other.item in parts.get(one.item, ())
        ):
            return True
    return _cancels(terms) and all(term.sign != "/" for term in terms)


def _periods(
    terms: Sequence[Term],
    direction: bool,
    asked: read.Years,
    figure_years: Sequence[int],
    latest: Mapping[str, int],
) -> list[list[int]]:
    """The years the lines are needed for. An empty list keeps the years of the lines."""
    if len({term.year for term in terms}) > 1:
        return [[]]
    if asked.meant:
        wanted = sorted(asked.meant & set(figure_years))
        return [wanted] if wanted else []
    last = min(latest[term.company] for term in terms)
    return [[last - 1, last] if direction else [last]]


def _calculation(
    terms: Sequence[Term], years: Sequence[int], strange: Sequence[str]
) -> Iterator[Step]:
    """A ratio with a name, a change of one line, or a formula of its own."""
    company = terms[0].company
    if not years and len(terms) == 2:
        new, old = terms
        if (new.company, new.item) == (old.company, old.item) and old.sign == "-":
            yield line(company, new.item, sorted({new.year, old.year}), True)
            return
    if years and len({term.company for term in terms}) == 1:
        own = [{term.item for term in terms if term.sign == sign} for sign in ("+", "-", "/")]
        for name, ratio in RATIOS.items():
            if own == [set(ratio.plus), set(ratio.minus), set(ratio.divided_by)]:
                yield RatioStep(company=company, name=name, years=[*years])
                return
    companies = " and ".join(dict.fromkeys(term.company for term in terms))
    moved = [tuple(t.model_copy(update={"year": year}) for t in terms) for year in years]
    for these in moved or [tuple(terms)]:
        yield CalculationStep(
            company=companies,
            terms=these,
            years=[max(term.year for term in these)],
            not_named=tuple(strange),
        )


def line(company: str, item: str, years: Sequence[int], change: bool) -> Step:
    if item in RATIOS:
        return RatioStep(company=company, name=item, years=[*years], change=change)
    kind = ChangeStep if change else FactStep
    return kind(company=company, item=item, years=[*years])
