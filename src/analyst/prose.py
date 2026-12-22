"""Checks a sentence about running text: every number with its unit, year, sign and meaning."""

import re
from collections.abc import Iterator, Sequence
from itertools import pairwise

from analyst import wording
from analyst.amounts import (
    YEAR,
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
_ANY_UNIT = (
    r"\s*(?:mboepd|mmboe|kt|[kmgt]wh?\b|tj|mw|tonnes|tons|kilotons|barrels|bbl|boe|cubic|customers|people"
    r"|employees|stations|years?\b|months?\b|days?\b|%|percent)"
)
_DATE = re.compile(
    r"\b(January|February|March|April|May|June|July|August|September|October|November|December)"
    r"\s+(20\d\d)"
)
_COMPANY = re.compile(
    r"^\W*(?:the )?(?P<name>[A-ZÁÉÍÓÖŐÚÜŰ][\w.-]*(?: [\w.-]+){0,3}?)"
    r" (?:Kft|Zrt|ZRt|Nyrt|Plc|Ltd|Llc|B\.V|GmbH|a\.s|s\.r\.o|d\.o\.o)\b"
)


def problems(finding: Finding) -> Iterator[str]:
    year = finding.passage.year
    sentence, quote = with_years(finding.sentence, year), with_years(finding.quote, year)
    claimed, printed = amounts(sentence), amounts(quote)
    pairs = [(a, [p for p in printed if _is_meant(sentence, a, p, quote)]) for a in claimed]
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
        has_loss = wording.LOSS.search(quote) or wording.MINUS.search(quote)
        if same and wording.LOSS.search(sentence) and wording.PROFIT.search(quote) and not has_loss:
            yield f"{a.digits} is not negative in the quote"
        said = _year_in(sentence, a, claimed)
        is_settled = said and [said] == [_year_in(quote, one, printed) for one in same]
        if len(same) == 1 and not is_settled:
            yield from _something_else(sentence, a, claimed, quote, same[0], printed)
        if len(same) == len(claimed) == 1:
            yield from _neighbour(sentence, a, quote, same[0], printed)
    yield from _dates(finding, sentence, quote)
    yield from against_itself(sentence, claimed)
    yield from _direction(sentence, quote, printed, year)
    for one, other in (wording.EXPLICIT_LIMITS, wording.EXPLICIT_LIMITS[::-1]):
        if (word := one.search(sentence)) and not one.search(quote) and other.search(quote):
            yield f"{word[0]!r} is the opposite limit"
    yield from _negation(sentence, quote)
    yield from _company(finding, claimed)


def _is_meant(sentence: str, a: Amount, printed: Amount, quote: str) -> bool:
    if a.percent and not printed.percent:  # "between 10 and 17%"
        behind = r"\s*(?:and|to|or|[-–])\s*\d[\d.,]*\s*(?:%|per\s?cent)"  # noqa: RUF001
        if re.match(behind, quote[printed.end :]):
            return is_same(a._replace(percent=False), printed)
    has_no_unit = not (printed.currency or printed.scale)
    if (a.currency or a.scale) and has_no_unit and not _is_money(a, printed, quote):
        return False
    return is_same(a, printed) or is_about(sentence, a, printed)


def _is_money(a: Amount, printed: Amount, quote: str) -> bool:
    """ "94.7 mboepd" may not become "HUF 94.7 billion", but "(2024: 72,464)" is in HUF as well."""
    if re.match(_ANY_UNIT, quote[printed.end :], re.IGNORECASE):
        return False
    units = [one for one in amounts(quote) if one.currency]
    return not units or any(
        (not a.currency or one.currency == a.currency) and (not a.scale or one.scale)
        for one in units
    )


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


def _dates(finding: Finding, sentence: str, quote: str) -> Iterator[str]:
    """The year of an event, which no number of the sentence belongs to."""
    said, real = set(_DATE.findall(_plain_dates(sentence))), set(_DATE.findall(_plain_dates(quote)))
    for month, year in sorted(said - real):
        if any(month == other for other, _ in real):
            yield f"{month} {year} is not in the quote"
    known = {
        finding.passage.year,
        *map(int, re.findall(r"20\d\d", f"{quote} {finding.passage.section}")),
    }
    for year in sorted(set(map(int, YEAR.findall(finding.sentence))) - known):
        if not is_compared(sentence, year):
            yield f"{year} is not in the quote"


def _plain_dates(text: str) -> str:
    return re.sub(r"\s+of\s+(?=[A-Z]|20\d\d)|\s+", " ", text)


def role(text: str, a: Amount) -> str:
    """The number is the size of a "change", or the "level" after it, or neither is clear."""
    front = re.sub(r"[-–(]?\s*(?:HUF|EUR|USD|[€$])?\s*[-–+(]*$", "", text[: a.start])  # noqa: RUF001
    between = r"(?:(?!\b(?:than|compared)\b)[^.;,]){0,60}?"
    change = rf"\b{wording.CHANGED}\b{between}\b(?:by|of)(?: \w+)?\s*$"
    behind = rf"{_UNITS}\s*(?:\([^)]*\)\s*)?{wording.CHANGED}\b(?!\s+(?:than|to)\s*{_NO_YEAR})"
    if re.match(r"\s*to\s+(?:HUF|EUR|USD)?\s*\d", text[a.end :]):  # "a stake of 51% to 74%"
        return ""
    if re.search(change, front, re.I) or re.match(behind, text[a.end :], re.IGNORECASE):
        return "change"
    level = r"\b(?:to|at|reach\w*|amount\w* to|total\w*|was|were|is)\s*$"
    return "level" if re.search(level, front, re.IGNORECASE) else ""


def _role(sentence: str, a: Amount, quote: str, same: Sequence[Amount]) -> Iterator[str]:
    """ "HUF 7.4 billion down on the year before" became "EBITDA was HUF 7.4 billion"."""
    said, real = role(sentence, a), {role(quote, one) for one in same}
    if real == {"change"} and (said == "level" or not CHANGED.search(sentence)):
        yield f"{a.digits} is the size of a change in the quote, not an amount"
    if real == {"change"} and is_start(sentence, a) and not a.percent:  # not a growth of 4%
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
        near_by = r"\)?(?:\s*(?!(?:while|and|but)\b)[^\s,;]+){0,2}\s*"
        if between is not None and re.fullmatch(near_by, between):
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
    in_sentence, in_quote = (
        any(one.search(text) for one in wording.EXPLICIT_LIMITS) for text in (sentence, quote)
    )
    is_open = re.search(r"\bor (?:above|over|more|higher|larger|greater)\b", quote)
    if said and real == {""} and in_sentence and not in_quote and not is_open:
        yield f"'at least' or 'at most' is not in the quote for {a.digits}"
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


def _neighbour(
    sentence: str, a: Amount, quote: str, same: Amount, printed: Sequence[Amount]
) -> Iterator[str]:
    """ "177 income from rental and 229 expenses" became "a rental income of 229"."""
    said, own = stems(sentence), _name_behind(quote, same)
    for other in printed:
        name = _name_behind(quote, other)
        is_other = other.currency == same.currency and other.number != same.number
        if is_other and name - own and own - name and name <= said and not (own - name) & said:
            yield f"{a.digits} is said of something else in the quote"


def _name_behind(text: str, a: Amount) -> set[str]:
    """What a number counts, if that follows at once: "HUF 177 million income from rental"."""
    word = r"(?!(?:and|in|for|to|at|as)\b)[a-z]+"
    found = re.match(rf"\s*{word}(?:\s{word}){{1,2}}", text[a.end :])
    return stems(found[0]) - _MOVES if found else set()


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
    sentence: str, quote: str, printed: Sequence[Amount], report_year: int
) -> Iterator[str]:
    said, real = wording.direction(sentence), wording.direction(quote)
    opposite = "the quote says the opposite direction"
    if {said, real} == {"up", "down"}:
        yield opposite
    if {wording.quality(sentence), wording.quality(quote)} == {"better", "worse"}:
        yield opposite
    if not real:
        yield from _numbers_go(said, quote, printed, report_year)
    if wording.has_not(sentence) or wording.has_not(quote):
        return
    parts = [(stems(part) - _MOVES, wording.direction(part)) for part in wording.clauses(quote)]
    for clause in wording.clauses(sentence):
        words, way = stems(clause) - _MOVES, wording.direction(clause)
        best = max((len(words & other) for other, _ in parts), default=0)
        ways = {real for other, real in parts if len(words & other) == best}
        if (
            way
            and best >= 2
            and 2 * best >= len(words)
            and ways == {"down" if way == "up" else "up"}
        ):
            yield opposite


def _numbers_go(
    said: str, quote: str, printed: Sequence[Amount], report_year: int
) -> Iterator[str]:
    """ "22,986 (2024: 23,236)" is a fall, although the quote has no word for it."""
    if not said or len(printed) != 2:
        return
    years = [_year_in(quote, one, printed) for one in printed]
    if years.count(None) == 1 and report_year - 1 in years:
        years = [year or report_year for year in years]
    if None in years or years[0] == years[1]:
        return
    old, new = printed if (years[0] or 0) < (years[1] or 0) else printed[::-1]
    is_alike = (old.currency, old.scale, old.percent) == (new.currency, new.scale, new.percent)
    is_loss = old.negative or new.negative or wording.LOSS.search(quote)
    if is_alike and not is_loss and said != ("up" if new.number > old.number else "down"):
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
