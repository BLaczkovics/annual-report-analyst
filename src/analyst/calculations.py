"""From the lines a model picked for a calculation to the steps that carry it out. No model here.

The model reads a question in any words, but it also picks lines that have nothing to do with it.
A wrong sum looks as sure as a right one, so code only accepts lines that fit the question.
"""

import re
from collections.abc import Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from itertools import permutations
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

# Everyday words that mean the same line, by their stems. A word for a part of a line, such as bonds
# for debt, is not among them: the part would get the figure of the whole.
_GROUPS = (
    {"staff", "perso", "wage", "wages", "salar"},
    {"suppl", "payab"},
    {"custo", "recei", "clien"},
    {"stock", "inven"},
    {"loan", "debt", "borro"},
    {"plant", "prope", "equip", "facto", "fixed"},
    {"sales", "reven", "turno"},
    {"cash", "bank"},
    {"depre", "amort", "wear"},
    {"profi", "earn", "earni"},
)
_STAFF = min(_GROUPS[0])
_ALSO = {"employee benefits expense": "staff"}  # usual names of lines without a name in the app
_SHORT = {"PP&E": "property plant equipment", "D&A": "depreciation amortisation"}
# R&D, CO2, IT: too short for a stem, but they say what a figure is about.
_SHORT_WORD = re.compile(r"\b(?:[A-Za-z]&[A-Za-z]|(?!FY|Q\d|H\d)[A-Za-z]{1,3}\d\b|[A-Z]{2}\b)")
# They say how to calculate, or stand in too many lines to point at one.
_NO_NAME = stems(
    "less plus minus together combined sum added both difference cost value figure level size"
) | {"non", "net", "own", "paid", "payme"}
_WEAK = {"other", "curre"}
# What a longer name of the same line adds. Any other word makes it another line.
_SMALL_PRINT = {"financial", "attributable", "to", "the", "of", "owners", "parent", "company"}


@dataclass(frozen=True)
class Lines:
    """What the statements of the companies have, without values."""

    keys: Mapping[str, Mapping[str, str]] = field(default_factory=dict)  # name as printed -> key
    # The lines in each total, with 1 or -1 for whether they make it higher or lower
    parts: Mapping[str, Mapping[str, Mapping[str, int]]] = field(default_factory=dict)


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
    keys = lines.keys.get(company, {})
    known = {key: [printed, *names(words(key))] for printed, key in keys.items() if printed != key}
    known |= {ratio: names(words(ratio)) for ratio in RATIOS}
    known |= {key: [printed] for printed, key in keys.items() if printed == key}
    return next(
        (key for key, own in known.items() if wanted in {_bare(name, company) for name in own}),
        None,
    )


def _bare(name: str, company: str) -> str:
    """Without the company, years and small words, which a topic can have around a name."""
    found = re.findall(r"[^\W\d_]+", re.sub(rf"\b{re.escape(company)}\b", " ", name).casefold())
    small = {"s", "the", "in", "of", "for", "at", "and", "its", "total", "year", "end", "amount"}
    has_total = found[:1] == ["total"]
    return " ".join([*(["total"] if has_total else []), *(w for w in found if w not in small)])


def _meaning(text: str) -> set[str]:
    """The words of a text, with one word for everything that means the same."""
    for short, full in _SHORT.items():
        text = re.sub(re.escape(short), full, text, flags=re.IGNORECASE)
    found = {next((min(g) for g in _GROUPS if stem in g), stem) for stem in stems(text)}
    return (found | {word.casefold() for word in _SHORT_WORD.findall(text)}) - _NO_NAME


def _names(name: str, key: str) -> set[str]:
    return _meaning(" ".join([name, *names(words(key)), _ALSO.get(name.casefold(), "")]))


def is_another_line(company: str, chosen: str, asks: str, lines: Lines) -> bool:
    """Say whether a name has nothing of what is asked for, while other lines have all of it."""
    about = _meaning(re.sub(rf"\b{re.escape(company)}\b", " ", asks))
    keys = lines.keys.get(company, {})
    printed = " ".join(name for name, key in keys.items() if key == chosen)
    if not about or about & _names(printed, chosen):
        return False
    return any(about <= _names(name, key) for name, key in keys.items())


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
    """Say whether the lines that were picked are all that a text is about, for each company."""
    about = _meaning(re.sub("|".join(map(re.escape, lines.keys)), " ", topic))
    known: dict[str, set[str]] = {company: set() for company in companies}
    for company, name in _chosen(formula):
        if company in known:
            known[company] |= _names(name, lines.keys[company].get(name, name))
    return bool(about and known) and all(about <= own for own in known.values())


def _chosen(formula: Formula) -> Iterator[tuple[str, str]]:
    """The company and the name of every line that was picked."""
    for result in formula.results:
        for one in (*result.plus, *result.minus, *result.divided_by):
            company, name = one.line.split(": ", 1)
            yield company, name


def missing(formula: Formula, lines: Lines) -> list[str]:
    """Without the parts the model called missing although it picked their lines."""
    picked = [*dict.fromkeys(company for company, _ in _chosen(formula))]
    return [
        part
        for part in formula.missing
        if not covers(formula, part, read.companies(part, lines.keys) or picked, lines)
    ]


def for_people(question: str, formula: Formula, lines: Lines) -> Formula:
    """The number of people is in no statement, so their costs do not stand in for it."""
    if not read.asks_for_people(question):
        return formula

    def others(chosen: list[WrittenLine]) -> list[WrittenLine]:
        return [one for one in chosen if not is_staff(*one.line.split(": ", 1))]

    def is_staff(company: str, name: str) -> bool:
        return _STAFF in _names(name, lines.keys[company].get(name, name))

    results = [
        WrittenResult.model_construct(
            plus=others(one.plus), minus=others(one.minus), divided_by=others(one.divided_by)
        )
        for one in formula.results
    ]
    return formula.model_copy(update={"results": results, "missing": ["number of employees"]})


def without_a_line(formula: Formula, companies: Iterable[str]) -> list[str]:
    """The companies of the question for which nothing was picked."""
    picked = {company for company, _ in _chosen(formula)}
    return [company for company in companies if company not in picked]


def steps(
    question: str,
    formula: Formula,
    direction: bool,
    asked: read.Years,
    period: bool,
    figure_years: Sequence[int],
    latest: Mapping[str, int],
    lines: Lines,
) -> list[Step]:
    """The lines that were picked, as steps. Nothing is calculated if a part is no line.

    If one result does not fit the question, there is none at all: an answer with one of two
    companies would not say that the other one is left out.
    """
    is_whole = not missing(formula, lines)
    calculates = read.asks_to_calculate(question) and not names_no_line(question)
    if read.means_every_year(question):
        asked = read.Years(asked.named, frozenset(figure_years))
    found: list[Step] = []
    for written in formula.results:
        picked = _picked(question, written, lines)
        terms = [term for one in picked for term in one.terms]
        if not read.adds_years_up(question):
            picked, terms = _one_year(picked, terms)
        periods = _periods(terms, direction, asked, period, figure_years, latest)
        if not is_whole:  # the others stand in for what is missing
            terms = [term for one in picked if one.is_named for term in one.terms]
        strange = [*dict.fromkeys(one.name for one in picked if not one.is_named)]
        fits = _has_the_operation(question, terms)
        single = len(terms) == 1 or not (calculates and fits) or _cancels(terms)
        if not is_whole or (single and not strange):
            found += [
                line(term.company, term.item, years or [term.year], False)
                for years in periods
                for term in terms
            ]
        elif single or len(strange) > 1 or len(strange) == len(picked) or _overlap(terms, lines):
            return []
        else:
            for years in periods:
                found += _calculation(question, terms, years, strange)
    return found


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
            if re.search(r"\breceived\b", name) and not read.is_about_receiving(question):
                is_named = False  # "dividends" alone are those that were paid
            found.append(_Picked(name, terms, is_named))
    return found


def _closer(question: str, picked: str, known: Iterable[str]) -> str:
    """The same line without small print, if the question has all its words.

    For "other assets" the model took "Other current financial assets" in place of "Other current
    assets".
    """
    asked, own = _words(question), _words(picked)
    better = [
        name
        for name in known
        if _words(name) < own <= _words(name) | _SMALL_PRINT and _words(name) <= asked
    ]
    if own <= asked or picked in _SUMS:
        return picked
    return max(better, key=lambda name: len(_words(name)), default=picked)


def _words(text: str) -> set[str]:
    """The words as they stand there, with "non-current" as one and without "total"."""
    found = re.findall(r"non-\w+|[^\W\d_]+", re.sub(r"['’]s\b", "", text).casefold())  # noqa: RUF001
    return {word for word in found if word != "total"}


def _one_year(picked: list[_Picked], terms: list[Term]) -> tuple[list[_Picked], list[Term]]:
    """If the model took the same lines for each year, those of the last one.

    "Total provisions in 2024 and 2025" are two sums. The program repeats them for every year.
    """
    by_year: dict[int, set[tuple[str, str, Sign]]] = {}
    for term in terms:
        by_year.setdefault(term.year, set()).add((term.company, term.item, term.sign))
    first, *others = by_year.values() or [set()]
    if not others or any(other != first for other in others):
        return picked, terms
    last = max(by_year)
    kept = [one for one in picked if one.terms[0].year == last]
    return kept, [term for one in kept for term in one.terms]


def _has_the_operation(question: str, terms: Sequence[Term]) -> bool:
    """For "how many times" and "how much more", the model once added the lines up."""
    signs = {term.sign for term in terms}
    if "/" in signs:
        return True
    if read.share_or_multiple(question):
        return False
    return "-" in signs or not read.asks_for_a_difference(question)


def _cancels(terms: Sequence[Term]) -> bool:
    """A line that is added and taken away again. Above and below a division it can stand twice."""
    places = [(term.company, term.item, term.year) for term in terms]
    return len(places) > len(set(places)) and all(term.sign != "/" for term in terms)


def _overlap(terms: Sequence[Term], lines: Lines) -> bool:
    """Whether something would count twice, such as a total beside a part that it has in it.

    A part can be taken away from its total. What the total has already taken away cannot.
    """
    up = {"+": 1, "-": -1, "/": 1, "/-": -1}
    for one, other in permutations(terms, 2):
        if (one.company, one.year) != (other.company, other.year):
            continue
        if one.sign.startswith("/") != other.sign.startswith("/"):
            continue
        same_way = up[one.sign] * up[other.sign]
        inside = lines.parts.get(one.company, {}).get(one.item, {}).get(other.item)
        if (one.item == other.item and same_way > 0) or (
            inside is not None and inside in (0, same_way)
        ):
            return True
    return False


def _periods(
    terms: Sequence[Term],
    direction: bool,
    asked: read.Years,
    period: bool,
    figure_years: Sequence[int],
    latest: Mapping[str, int],
) -> list[list[int]]:
    """The years the lines are needed for. An empty list keeps the years of the lines."""
    if len({term.year for term in terms}) != 1:
        return [[]] if terms else []
    if asked.meant:
        wanted = sorted(asked.meant & set(figure_years))
        return [wanted] if wanted else []
    # "last year" is the one the model picked
    last = terms[0].year if period else min(latest[term.company] for term in terms)
    return [[last - 1, last] if direction and last - 1 in figure_years else [last]]


def _calculation(
    question: str, terms: Sequence[Term], years: Sequence[int], strange: Sequence[str]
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
        percent = read.share_or_multiple(question) == "percent"
        for name, ratio in RATIOS.items():
            if percent and ratio.unit == "times":  # it would be given as 0.23
                continue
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
