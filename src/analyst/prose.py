"""Checks a sentence about running text: every number with its unit, year, sign and meaning."""

import re
from collections.abc import Iterator, Mapping, Sequence
from itertools import pairwise

from analyst import wording
from analyst.amounts import (
    Amount,
    amounts,
    is_about,
    is_compared,
    is_same,
    is_start,
    with_years,
    year_of,
)
from analyst.types import Finding
from analyst.wording import stems

CHANGED = re.compile(rf"\b{wording.CHANGED}\b", re.IGNORECASE)
_NO_YEAR = r"(?:HUF|EUR|USD|(?!20\d\d\b)\d)"
_NEGATIVE = re.compile(
    r"\b(?:negative|loss)\b[^.;,]{0,40}$|[-–]\s?(?:HUF|EUR|USD)\s*$",  # noqa: RUF001
    re.IGNORECASE,
)
_ENDED = re.compile(r"\b(?:abolish|ceas|end|terminat|expir|scrap)\w*", re.IGNORECASE)
_MONTHS = stems(
    "January February March April May June July August September October November December"
)
_MOVES = stems(
    "increase decrease rose fell fall higher lower more less up down grew drop decline reduce"
)
_UNITS = r"(?:\s*(?:/\s?\w+|mboepd|kt|[GMT]Wh|TJ|MW|tonnes|tons|kilotons|percentage points?))?"
_COMPANY = re.compile(
    r"^\W*(?:the )?(?P<name>[A-ZÁÉÍÓÖŐÚÜŰ][\w.-]*(?: [\w.-]+){0,3}?)"
    r" (?:Kft|Zrt|ZRt|Nyrt|Plc|Ltd|Llc|B\.V|GmbH|a\.s|s\.r\.o|d\.o\.o)\b"
)


def problems(finding: Finding) -> Iterator[str]:
    year = finding.passage.year
    sentence, quote = with_years(finding.sentence, year), with_years(finding.quote, year)
    claimed, printed = amounts(sentence), amounts(quote)
    pairs = [(a, [p for p in printed if _is_meant(sentence, a, p)]) for a in claimed]
    for a, same in pairs:
        if not same:
            is_known = any(one.number == a.number for one in printed)
            unit = f"the quote does not say {_unit_of(a)} for {a.digits}"
            yield unit if is_known else f"{a.digits} is not in the quote"
    for a, same in pairs:
        yield from _year(sentence, a, claimed, quote, same, printed)
        yield from _role(sentence, a, quote, same)
        yield from _limit(sentence, a, quote, same)
        is_negative = [one.negative or _NEGATIVE.search(quote[: one.start]) for one in same]
        is_said = a.negative or wording.LOSS.search(sentence) or wording.MINUS.search(sentence)
        if is_negative and all(is_negative) and not is_said:
            yield f"{a.digits} is negative in the quote"
        said = _year_in(sentence, a, claimed)
        is_settled = said and [said] == [_year_in(quote, one, printed) for one in same]
        if len(same) == 1 and not is_settled:
            yield from _something_else(sentence, a, claimed, quote, same[0], printed)
    yield from against_itself(sentence, claimed)
    yield from _direction(sentence, claimed, quote, printed)
    for one, other in (wording.EXPLICIT_LIMITS, wording.EXPLICIT_LIMITS[::-1]):
        if (word := one.search(sentence)) and not one.search(quote) and other.search(quote):
            yield f"{word[0]!r} is the opposite limit"
    yield from _negation(sentence, quote)
    yield from _company(finding, claimed)


def _is_meant(sentence: str, a: Amount, printed: Amount) -> bool:
    return is_same(a, printed) or is_about(sentence, a, printed)


def _unit_of(a: Amount) -> str:
    names = {3: "thousand", 6: "million", 9: "billion", 12: "trillion"}
    return " ".join((a.currency, names.get(a.scale or 0, ""), "%" if a.percent else "")).strip()


def _year(
    sentence: str,
    a: Amount,
    claimed: Sequence[Amount],
    quote: str,
    same: Sequence[Amount],
    printed: Sequence[Amount],
) -> Iterator[str]:
    said = _year_in(sentence, a, claimed)
    real = {_year_in(quote, one, printed) for one in same}
    if said and same and None not in real and said not in real:
        yield f"{a.digits} is not the number of {said}"


def _year_in(text: str, a: Amount, others: Sequence[Amount]) -> int | None:
    """The year of a number. "17% less than in 2024" is a change of 2025."""
    own = re.match(r"[^.;,()]{0,25}?\b(?:in|at the end of) (20\d\d)\b", text[a.end :])
    if is_start(text, a) and own and not re.search(r"\bto\b", own[0]):
        return int(own[1])
    if is_start(text, a):  # "from 811 to 905 in 2025"
        after = next((one for one in others if one.start > a.start), None)
        year = year_of(text, after, others) if after else None
        return year - 1 if year else None
    year = year_of(text, a, others)
    if year and role(text, a) == "change" and is_compared(text, year):
        return year + 1
    return year


def role(text: str, a: Amount) -> str:
    """The number is the size of a "change", or the "level" after it, or neither is clear."""
    front = re.sub(r"[-–(]?\s*(?:HUF|EUR|USD|[€$])?\s*[-–+(]*$", "", text[: a.start])  # noqa: RUF001
    change = rf"\b{wording.CHANGED}\b(?:(?!\bthan\b)[^.;,]){{0,60}}?\b(?:by|of)(?: \w+)?\s*$"
    behind = rf"{_UNITS}\s*(?:\([^)]*\)\s*)?{wording.CHANGED}\b(?!\s+(?:than|to)\s*{_NO_YEAR})"
    if re.search(change, front, re.I) or re.match(behind, text[a.end :], re.IGNORECASE):
        return "change"
    level = r"\b(?:to|at|reach\w*|amount\w* to|total\w*|was|were|is)\s*$"
    return "level" if re.search(level, front, re.IGNORECASE) else ""


def _role(sentence: str, a: Amount, quote: str, same: Sequence[Amount]) -> Iterator[str]:
    """ "HUF 7.4 billion down on the year before" became "EBITDA was HUF 7.4 billion"."""
    said, real = role(sentence, a), {role(quote, one) for one in same}
    if real == {"change"} and (said == "level" or not CHANGED.search(sentence)):
        yield f"{a.digits} is the size of a change in the quote, not an amount"
    if real == {"level"} and said == "change":
        yield f"{a.digits} is an amount in the quote, not the size of a change"
    both = said == "change" and real == {"change"} and len(same) == 1
    if both and {_move_near(sentence, a), _move_near(quote, same[0])} == {"up", "down"}:
        yield f"the quote says the opposite direction of {a.digits}"


def _move_near(text: str, a: Amount) -> str:
    """The direction next to a number: "27 EUR/t lower", or before it: "fell by 27"."""
    begins = [one.end() for one in re.finditer(r"[;.]\s|\bwhile\b|, but", text[: a.start])]
    before = after = ""
    for one in wording.MOVE.finditer(text):
        way = "up" if one["up"] else "down"
        if (begins[-1] if begins else 0) <= one.start() < a.start:
            before = way
        between = text[a.end : one.start()] if one.start() >= a.end else None
        if between is not None and re.fullmatch(r"\)?(?:\s*[^\s,;]+){0,2}\s*", between):
            after = after or way
    return after or before


def _limit(sentence: str, a: Amount, quote: str, same: Sequence[Amount]) -> Iterator[str]:
    ends = {
        place: end
        for least, most in wording.range_ends(quote)
        for place, end in ((least, "least"), (most, "most"))
    }
    real = {ends.get(p.start) or wording.limit_before(quote[: p.start]) for p in same}
    said = wording.limit_before(sentence[: a.start])
    if said and real in ({"most"}, {"least"}) and said not in real:
        yield f"{a.digits} is a limit in the other direction"
    up_to = [re.search(r"\bup to\W*$", quote[: one.start], re.IGNORECASE) for one in same]
    if up_to and all(up_to) and not said:
        yield f"'up to' is missing before {a.digits}"


def _something_else(
    sentence: str,
    a: Amount,
    claimed: Sequence[Amount],
    quote: str,
    same: Amount,
    printed: Sequence[Amount],
) -> Iterator[str]:
    """ "Gas costs rose by 1.7 billion, and staff costs by 1.9" became "gas costs rose by 1.9"."""
    said = near(sentence, a, claimed)
    own = near(quote, same, printed)
    for other in printed:
        is_alike = other.percent == same.percent and other.currency == same.currency
        if other.number == same.number or not is_alike:
            continue
        others = near(quote, other, printed)
        if own - others and said & (others - own) and not said & (own - others):
            yield f"{a.digits} is said of something else in the quote"


def near(text: str, a: Amount, others: Sequence[Amount]) -> set[str]:
    """The words of the part of a sentence that has this number."""
    before = max((one.end for one in others if one.end <= a.start), default=0)
    after = min((one.start for one in others if one.start >= a.end), default=len(text))
    parts = r"[;,]|\.\s|\band\b|\bwhile\b"
    front, behind = re.split(parts, text[before : a.start]), re.split(parts, text[a.end : after])
    return stems(f"{front[-1]} {behind[0]}") - _MONTHS - _MOVES


def against_itself(sentence: str, claimed: Sequence[Amount]) -> Iterator[str]:
    """ "Fell from 4 to 5"."""
    said = wording.direction(sentence)
    for a, b in pairwise(claimed):
        between = sentence[a.end : b.start]
        is_change = is_start(sentence, a) and re.search(r"\bto\W*(?:HUF|EUR|USD)?\W*$", between)
        is_alike = (a.currency, a.scale, a.percent) == (b.currency, b.scale, b.percent)
        is_loss = a.negative or b.negative or wording.LOSS.search(sentence)
        way = "up" if b.number > a.number else "down"
        if (
            is_change
            and is_alike
            and not is_loss
            and a.number != b.number
            and said not in ("", way)
        ):
            yield f"from {a.digits} to {b.digits} is the other way"


def _direction(
    sentence: str, claimed: Sequence[Amount], quote: str, printed: Sequence[Amount]
) -> Iterator[str]:
    said, real = wording.direction(sentence), wording.direction(quote)
    if {said, real} == {"up", "down"}:
        yield "the quote says the opposite direction"
    if {wording.quality(sentence), wording.quality(quote)} == {"better", "worse"}:
        yield "the quote says the opposite direction"
    by_year: Mapping[int | None, Amount] = {_year_in(quote, p, printed): p for p in printed}
    if said and not real and len(printed) == 2 == len(by_year) and None not in by_year:
        (_, old), (_, new) = sorted(by_year.items(), key=lambda one: one[0] or 0)
        alike = (old.currency, old.scale, old.percent) == (new.currency, new.scale, new.percent)
        is_loss = old.negative or new.negative or wording.LOSS.search(quote)
        if alike and not is_loss and said != ("up" if new.number > old.number else "down"):
            yield "the numbers of the quote go the other way"


def _negation(sentence: str, quote: str) -> Iterator[str]:
    """ "Not expected" may not become "expected", even if there is another "not"."""
    said, printed = wording.has_not(sentence), wording.has_not(quote)
    has_ended = re.search(r"\bno longer\b", sentence) and _ENDED.search(quote)
    is_later = re.search(r"\bnot yet\b", sentence) and re.search(r"\beffective\b", quote)
    is_added = said and not printed and not has_ended and not is_later
    if is_added or (printed and not said and wording.is_negated(quote, sentence)):
        yield f"{said or printed!r} is only in one of quote and sentence"
    for text, opposite in ((quote, sentence), (sentence, quote)):
        negated, also = (
            {stem for word in wording.NEGATED.findall(one) for stem in stems(word)}
            for one in (text, opposite)
        )
        plain, own = (stems(wording.NEGATED.sub(" ", one)) for one in (opposite, text))
        no_after = {s for word in re.findall(r"(\w+) no\b", opposite) for s in stems(word)}
        for stem in sorted((negated & plain) - also - own - no_after) if not is_later else ():
            yield f"{stem!r} is negated in only one of quote and sentence"


def _company(finding: Finding, claimed: Sequence[Amount]) -> Iterator[str]:
    """The revenue of a subsidiary is not that of the group."""
    found = _COMPANY.match(finding.quote)
    if not found or not claimed:
        return
    names = [word for word in found["name"].split() if word not in ("MOL", "MVM", "Group")]
    if names and not any(name.casefold() in finding.sentence.casefold() for name in names):
        yield f"this is about {found['name']}"
