"""Checks what the model wrote about passages before anyone sees it. No model is involved.

Sentences about figures of the statements need no check here: code writes them.
"""

import re

from analyst import support
from analyst.quotes import is_cut, is_quoted
from analyst.types import Finding, Reading
from analyst.wording import MOVE, direction, stems

_YEAR = re.compile(r"\b20\d\d\b")
_NUMBER = re.compile(r"\d(?:[\d.,]*\d)?")


def problem(finding: Finding) -> str | None:
    """Say what is wrong with a finding, or return None."""
    if is_cut(finding):
        return "the quote is only the end of a sentence"
    if not is_quoted(finding):
        return "the quote is not in the passage word for word"
    passage, sentence = finding.passage, finding.sentence
    if not sentence.strip():
        return "the sentence is empty"
    around = f"{passage.report} {passage.section} {passage.text}"
    known = {passage.year, passage.year - 1, *map(int, _YEAR.findall(around))}
    for year in _YEAR.findall(sentence):
        if int(year) not in known:
            return f"{year} is not in the quote"
    return support.problem(finding)


def wrong(reading: Reading) -> list[tuple[Finding, str]]:
    """Return each finding whose sentence must not be shown, with the reason."""
    if reading.stated == "no":  # only its quotes are shown
        return []
    return [(finding, reason) for finding in reading.findings if (reason := problem(finding))]


def problems(reading: Reading) -> dict[str, str]:
    """The same by sentence, for the second draft."""
    return {finding.sentence: reason for finding, reason in wrong(reading)}


def says_the_same(one: str, other: str, quote: str = "") -> bool:
    """Say whether two sentences from the same quote repeat each other."""
    first, second = ({*re.findall(r"\w+", text.casefold())} for text in (one, other))
    if direction(one) != direction(other):
        return False
    if _proper_names(one) - second and _proper_names(other) - first:  # "Slovakia" and "Croatia"
        return False
    years, others = (set(_YEAR.findall(text)) for text in (one, other))
    if years and others and years != others:
        return False
    a, b = (set(_NUMBER.findall(_YEAR.sub("", text))) for text in (one, other))
    if a or b:
        known = stems(quote)  # "sales of fuel rose by 4%, and sales of gas rose by 4%"
        own, own_too = ((stems(x) - stems(y)) & known for x, y in ((one, other), (other, one)))
        return bool(a and b) and (a <= b or b <= a) and not (own and own_too)
    return 2 * len(first & second) >= len(first | second)


def adds_nothing(later: str, earlier: str, quote: str) -> bool:
    """Say whether the later sentence gives only a part of what the earlier one says."""
    if says_the_same(later, earlier, quote):
        return True
    numbers, others = (set(_NUMBER.findall(text)) for text in (later, earlier))  # years as well
    ways, other_ways = (
        {"up" if one["up"] else "down" for one in MOVE.finditer(text)} for text in (later, earlier)
    )
    is_part = numbers <= others and ways <= other_ways
    has_amount = bool(_NUMBER.search(_YEAR.sub("", later)))
    return has_amount and is_part and stems(later) & stems(quote) <= stems(earlier)


def _proper_names(text: str) -> set[str]:
    """Words with a capital letter inside a sentence."""
    return {name.casefold() for name in re.findall(r"(?<=\s)[A-Z]\w+", text)}
