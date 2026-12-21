"""Says whether a quote supports the sentence that the model made of it. No model is involved.

The quote is real, but a number of it can be given for the wrong year, with the wrong sign or
unit, or for something else, and a reason can be added. Where code cannot tell, it does not guess:
the sentence is not shown, and the words of the report stand in its place.
"""

import re
from collections.abc import Iterator, Mapping, Sequence
from decimal import Decimal
from itertools import chain, combinations

from analyst import tables, wording
from analyst.amounts import (
    YEAR,
    Amount,
    amounts,
    currency_of,
    is_about,
    is_rounded,
    is_same,
    is_start,
    scale_of,
    with_years,
    year_of,
)
from analyst.quotes import printed_lines
from analyst.tables import Column, Row
from analyst.types import Finding, Passage
from analyst.wording import stems

SEGMENTS = (
    "Upstream", "Downstream", "Gas Midstream", "Consumer Services", "Circular Economy Services",
    "Wholesale", "Retail", "Generation", "Infrastructure", "International",
)  # fmt: skip
_OF_A_SEGMENT = re.compile(
    r"\bEBITDA\b|\bEBIT\b|operating profit|\bcapex\b|capital expenditure|revenue", re.IGNORECASE
)
_GENERAL = stems(
    "EBITDA EBIT operating profit capex capital expenditure revenue clean CCS based excluding"
    " special items"
)
_PHYSICAL = {
    "kt": "kt", "kiloton": "kt", "kilotons": "kt", "kilotonnes": "kt", "thousand tonnes": "kt",
    "thousand tons": "kt", "tonnes": "t", "tons": "t", "gwh": "gwh", "twh": "twh", "mwh": "mwh",
    "tj": "tj", "mw": "mw", "gw": "gw", "mboepd": "mboepd", "mcm": "mcm", "bcm": "bcm",
}  # fmt: skip
_PHYSICAL_UNIT = rf"\b(?:{'|'.join(sorted(_PHYSICAL, key=len, reverse=True))})\b"
_CHANGED = re.compile(rf"\b{wording.CHANGED}\b", re.IGNORECASE)
_PART_OF_GROUP = re.compile(r"non-controlling interest|associate|joint venture", re.IGNORECASE)
_MEASURES = tuple(
    re.compile(words, re.IGNORECASE)
    for words in (
        r"\bEBITDA\b",
        r"operating profit|\bEBIT\b",
        r"\bcapex\b|capital expenditure|investment",
        r"revenue|\bsales\b",
        r"depreciation|amorti[sz]ation",
        r"impairment",
    )
)
_PLACES = tuple(
    re.compile(rf"\b(?:{words})\b")
    for words in (
        "Hungar(?:y|ian)", "Croatian?", "Slovak(?:ian?)?", "Slovenian?", "Romanian?", "Serbian?",
        "Czech(?:ia)?", "Poland|Polish", "Austrian?", "German(?:y)?", "Ital(?:y|ian)", "Russian?",
        "Pakistani?", "Ukrain(?:e|ian)", "EU|Europe(?:an)?", "Chin(?:a|ese)", "Iraqi?",
        "Azerbaijani?", "Bulgarian?", "Turk(?:ey|ish)", "Kazakh(?:stan)?",
    )
)  # fmt: skip
_NO_YEAR = r"(?:HUF|EUR|USD|(?!20\d\d\b)\d)"
_NEGATIVE = re.compile(
    r"\b(?:negative|loss)\b[^.;,]{0,40}$|[-–]\s?(?:HUF|EUR|USD)\s*$",  # noqa: RUF001
    re.IGNORECASE,
)
_CLAUSE = re.compile(r"[;.]\s+(?=[A-Z•])|,?\s+\b(?:while|whereas|alongside)\b")
_ENDS = ("least", "most")
_ENDED = re.compile(r"\b(?:abolish|ceas|end|terminat|expir|scrap)\w*", re.IGNORECASE)
_MONTHS = stems(
    "January February March April May June July August September October November December"
)
_MOST_CELLS = 80  # letters: a longer line with one number is running text


def problem(finding: Finding) -> str | None:
    """The first reason why the quote does not support the sentence."""
    lines = printed_lines(finding)
    passage = finding.passage
    rows = [row for line in lines if (row := tables.read(passage.text, line, passage.year))]
    rows = [row for row in rows if len(row.cells) > 1 or len(row.label) <= _MOST_CELLS]
    in_text = re.search(r"[a-z)\d][.;](?:\s|$)", finding.quote)
    if in_text and all(len(row.cells) == 1 for row in rows):
        rows = []  # lines of a sentence that happen to end in a number
    if rows:
        units = [*lines, *(line for row in rows for line in row.above), passage.section]
        found = _about_rows(finding, rows)
    else:
        units = lines
        found = _about_text(finding)
    return next(chain(found, _physical_units(finding, units), _in_general(finding)), None)


# Rows of tables


def _about_rows(finding: Finding, rows: Sequence[Row]) -> Iterator[str]:
    """Each number of the sentence belongs to the row that has it."""
    passage = finding.passage
    sentence = with_years(finding.sentence, passage.year)
    claimed = amounts(sentence)
    by_year = {id(row): _values(row) for row in rows}
    labels = [one.number for row in rows for one in amounts(row.label)]  # "5% decrease"
    used = {a.start for a in claimed if a.number in labels}
    reasons: list[str] = []
    for row in rows:
        own = [a for a in claimed if any(_is_cell(a, value) for value in _numbers(row))]
        used |= {a.start for a in own}
        if own or (len(rows) == 1 and wording.MOVE.search(sentence)):
            reasons.append(next(_about_row(sentence, own, claimed, row, passage), ""))
    for a in claimed:
        if a.start not in used and not any(_is_difference(a, by_year[id(row)]) for row in rows):
            yield f"{a.digits} is not in the quote"
    if reasons and "" not in reasons:
        yield reasons[0]
    if len(rows) > 1:
        yield from _exchanged_rows(sentence, claimed, rows)


def _about_row(
    sentence: str, own: Sequence[Amount], claimed: Sequence[Amount], row: Row, passage: Passage
) -> Iterator[str]:
    if not row.columns and len(row.cells) > 1:
        yield "the table does not show which column this is"
        return
    columns = row.columns or (Column("value", passage.year),)
    by_year = _values(row)
    years = {int(year) for year in YEAR.findall(sentence)}
    for a in own:
        places = [
            (column, value)
            for column, cell in zip(columns, row.cells, strict=True)
            if (value := tables.number(cell)) is not None and _is_cell(a, value)
        ]
        column, value = places[0]
        if all(place.kind == "part" for place, _ in places):
            yield f"the table does not show what {a.digits} is a part of"
        year = year_of(sentence, a, claimed)
        if year is None and not is_start(sentence, a):
            year = years.pop() if len(years) == 1 else passage.year
            years = {year}
        if row.columns and year and not any(_is_of(place, year) for place, _ in places):
            yield f"{a.digits} is the number of {column.year}"
        yield from _sign(sentence, a, value, column, row)
        yield from _unit(a, places, row, passage)
        if all(place.kind == "change" for place, _ in places) and (
            _role(sentence, a) == "level" or not _CHANGED.search(sentence)
        ):
            yield f"{a.digits} is a change in the table, not an amount"
        is_change = value > 0 and column.kind in ("value", "total") and "%" not in row.label
        if is_change and _role(sentence, a) == "change" and not _is_difference(a, by_year):
            yield f"{a.digits} is an amount in the table, not the size of a change"
    yield from _direction(sentence, by_year, row)
    words = stems(row.label)
    if (words and not words & stems(sentence)) or _is_opposite(sentence, row.label):
        yield f"the row is about {row.label!r}"
    if words <= {"total"} and _is_one_of_many(row, passage):
        yield f"the table does not show what {row.label!r} is the total of"
    yield from _heading(sentence, row, passage)
    yield from _measure(sentence, row)
    yield from _part_of_group(sentence, row, passage)


def _is_opposite(sentence: str, label: str) -> bool:
    """ "Current" is a part of "non-current", and means the opposite."""
    pattern = r"\b(non-?\s?)?(current|controlling|fuel|financial|recurring)\b"
    said, printed = ({(bool(a), b.casefold()) for a, b in re.findall(pattern, text, re.IGNORECASE)}
                     for text in (sentence, label))  # fmt: skip
    return any((not non, word) in said and (non, word) not in said for non, word in printed)


def _is_one_of_many(row: Row, passage: Passage) -> bool:
    lines = [tables.cells(line) for line in passage.text.splitlines()]
    return sum(bool(values) and label == row.label for label, values in lines) > 1


def _measure(sentence: str, row: Row) -> Iterator[str]:
    """ "Upstream" is a row of the operating profit, and also one of the capital expenditure."""
    if any(words.search(row.label) for words in _MEASURES):
        return
    for line in reversed(row.above):
        printed = [words for words in _MEASURES if words.search(line)]
        if printed:
            said = [words for words in _MEASURES if words.search(sentence)]
            if said and not any(words in printed for words in said):
                yield f"the row belongs to {' '.join(line.split())[:60]!r}"
            return


def _part_of_group(sentence: str, row: Row, passage: Passage) -> Iterator[str]:
    """The notes print the accounts of some subsidiaries. Their profit is not that of the group."""
    part = _PART_OF_GROUP.search(passage.section)
    if not part or _PART_OF_GROUP.search(f"{sentence} {row.label}"):
        return
    names = set(re.findall(r"(?<=\s)[A-Z][\w-]+|\b[A-Z]{3,}\b", sentence))
    names -= {"Group", "HUF", passage.company}
    if not any(re.search(rf"\b{re.escape(name)}\b", passage.text) for name in names):
        yield f"the table is about {part[0]}, not about the group"


def _numbers(row: Row) -> list[Decimal]:
    return [value for cell in row.cells if (value := tables.number(cell)) is not None]


def _values(row: Row) -> dict[int, Decimal]:
    """The value of each year. If a table has them in two currencies, those of the first."""
    found: dict[int, Decimal] = {}
    for column, cell in zip(row.columns, row.cells, strict=False):
        if column.kind == "value" and (value := tables.number(cell)) is not None:
            found.setdefault(column.year, value)
    return dict(sorted(found.items()))


def _is_cell(a: Amount, value: Decimal) -> bool:
    """Tables are in millions as a rule, and sentences often in billions."""
    value = abs(value)
    in_billions = a.scale == 9 and value >= 100 and is_rounded(a.number, value / 1000)
    in_trillions = a.scale == 12 and is_rounded(a.number, value / 1_000_000)
    return a.number == value or in_billions or in_trillions


def _is_difference(a: Amount, by_year: Mapping[int, Decimal]) -> bool:
    """A subtraction that code can check itself: "it fell by 1,049.7 billion"."""
    values = list(by_year.values())
    return len(values) == 2 and _is_cell(a, values[1] - values[0])


def _is_of(column: Column, year: int) -> bool:
    """A change belongs to both of its years."""
    return column.year == year or (column.kind in ("change", "percent") and column.year == year + 1)


def _sign(sentence: str, a: Amount, value: Decimal, column: Column, row: Row) -> Iterator[str]:
    if column.kind in ("change", "percent"):
        said = wording.direction(sentence)
        is_cost = any(number < 0 for number in _numbers(row)[:2])  # a cost of -5 after -4 has risen
        if said and value and not is_cost and said != ("up" if value > 0 else "down"):
            yield f"the sign of {a.digits} says the opposite"
        return
    label = wording.LOSS.sub("", row.label)
    if value < 0 and not a.negative:
        if not wording.MINUS.search(label) and not wording.MINUS.search(sentence):
            yield f"{a.digits} is negative in the table"
        elif re.search(r"\bloss|\bgain", row.label, re.IGNORECASE):
            loss_first = re.match(r"\W*(?:net )?(?:\w+ )?\(gains?\)\s*/\s*loss", row.label, re.I)
            said_loss, said_profit = (
                bool(words.search(sentence)) for words in (wording.LOSS, wording.PROFIT)
            )
            if (said_loss and not said_profit) if loss_first else (said_profit and not said_loss):
                yield f"the sign of {a.digits} says the opposite"
    elif value > 0:
        is_result = re.match(r"(?!.*\b(?:loss|income tax))", row.label, re.I) and re.search(
            r"profit|gain|income|result|EBITDA", row.label, re.IGNORECASE
        )
        only_gains = all(number >= 0 for number in _numbers(row))
        if a.negative or (is_result and only_gains and wording.LOSS.search(sentence)):
            yield f"{a.digits} is not negative in the table"


def _unit(
    a: Amount, places: Sequence[tuple[Column, Decimal]], row: Row, passage: Passage
) -> Iterator[str]:
    kinds = {column.kind for column, _ in places}
    if kinds == {"percent"}:
        if a.currency or a.scale:
            yield f"{a.digits} is a percentage"
        return
    around = " ".join((row.label, *row.above))
    if a.percent and "percent" not in kinds:
        if not re.search(r"%|percent|share|ratio|rate|margin", f"{around} {' '.join(row.cells)}"):
            yield f"{a.digits} is no percentage"
        return
    if row.blocks and a.currency:
        half = len(row.cells) // 2
        own = {
            row.blocks[n >= half]
            for n, cell in enumerate(row.cells)
            if (value := tables.number(cell)) is not None and _is_cell(a, value)
        }
        if a.currency not in {unit.currency for unit in own}:
            yield f"{a.digits} is not in {a.currency}"
        elif a.scale and a.scale not in {scale_of(unit.scale) for unit in own}:
            yield f"the scale of {a.digits} is another one"
        return
    # Both companies report in HUF, so a table without a currency is in HUF.
    printed = re.findall(r"HUF|EUR|USD|CZK|CNY|€|\$", f"{around} {passage.section} {passage.text}")
    if a.currency and a.currency not in {"HUF", *map(currency_of, printed)}:
        yield f"the passage does not say {a.currency}"
    is_large = a.currency and not a.scale and abs(places[0][1]) >= 1000
    if is_large and not re.search(r"\bper\b|/|EPS|price", around):
        yield f"the scale of {a.digits} is missing"
    if a.scale:
        near = re.findall(r"thousand|million|billion|\bmn\b|\bbn\b", f"{around} {passage.section}")
        all_over = re.findall(r"(?:HUF|USD|EUR) (thousand|million|billion|mn|bn)\b", passage.text)
        scales = [scale_of(word) for word in near or all_over[:1]]
        if not scales and (passage.kind == "notes" or passage.company == "MVM"):
            scales = [6]  # what both state for all their tables
        is_exact = any(a.number == abs(value) for _, value in places)
        by = 0 if is_exact else 6 if a.scale == 12 else 3
        if a.scale - by not in scales:
            yield f"the table does not give {a.digits} in this scale"


def _direction(sentence: str, by_year: Mapping[int, Decimal], row: Row) -> Iterator[str]:
    if len(by_year) < 2 or not (said := wording.direction(sentence)):
        return
    old, new = list(by_year.values())[-2:]
    if old * new < 0 or old == new or "%" in row.label:
        return
    grown = abs(new) > abs(old)
    if new < 0 and not wording.MINUS.search(f"{row.label} {sentence}"):
        grown = not grown
    if said != ("up" if grown else "down"):
        yield "the numbers of the row go the other way"


def _heading(sentence: str, row: Row, passage: Passage) -> Iterator[str]:
    """ "Croatia" stands below crude oil and again below natural gas. Is it the right one?"""
    said, name = stems(sentence), stems(row.label)
    lines = [(line, *tables.cells(line)) for line in passage.text.splitlines()]
    same = [n for n, (_, label, values) in enumerate(lines) if values and stems(label) == name]
    if not name or len(same) < 2:
        return
    meant: dict[int, int] = {}  # rows below a heading that the sentence names, with its length
    for n, (line, label, values) in enumerate(lines):
        if n in same or len(line) > 110:
            continue
        is_header = not values or YEAR.search(line)
        heading = YEAR.split(re.sub(r"\([^)]*\)|\bFY\b", " ", line))[0] if is_header else label
        words = stems(heading) - name
        below = next((place for place in same if place > n), None)
        if words and words <= said and below is not None:
            meant[below] = max(meant.get(below, 0), len(words))
    if meant and meant.get(row.line, 0) < max(meant.values()):
        yield f"{row.label!r} stands below another heading"


def _exchanged_rows(sentence: str, claimed: Sequence[Amount], rows: Sequence[Row]) -> Iterator[str]:
    for a in claimed:
        near = _around(sentence, a, claimed)
        own = [row for row in rows if any(_is_cell(a, value) for value in _numbers(row))]
        others = [row for row in rows if row not in own]
        if own and not any(stems(row.label) <= near for row in own):
            for row in others:
                if stems(row.label) and stems(row.label) <= near:
                    yield f"{a.digits} is not the number of {row.label!r}"


# Running text


def _about_text(finding: Finding) -> Iterator[str]:
    year = finding.passage.year
    sentence, quote = with_years(finding.sentence, year), with_years(finding.quote, year)
    claimed, printed = amounts(sentence), amounts(quote)
    pairs: list[tuple[Amount, list[Amount]]] = []
    for a in claimed:
        same = [p for p in printed if is_same(a, p) or is_about(sentence, a, p)]
        if not same:
            known = any(one.number == a.number for one in printed)
            yield (
                f"the quote does not say {_unit_of(a)} for {a.digits}"
                if known
                else f"{a.digits} is not in the quote"
            )
        pairs.append((a, same))
    for a, same in pairs:
        said, real = year_of(sentence, a, claimed), {year_of(quote, p, printed) for p in same}
        moved_from = {year + 1 for year in real if year and _role(quote, same[0]) == "change"}
        if said and None not in real and said not in real | moved_from:
            yield f"{a.digits} is not the number of {said}"
        yield from _role_problem(sentence, a, quote, same)
        ends = [end for pair in wording.range_ends(quote) for end in zip(pair, _ENDS, strict=True)]
        limits = {
            dict(ends).get(one.start) or wording.limit_before(quote[: one.start]) for one in same
        }
        limit = wording.limit_before(sentence[: a.start])
        up_to = [re.search(r"\bup to\W*$", quote[: one.start], re.IGNORECASE) for one in same]
        if up_to and all(up_to) and not limit:
            yield f"'up to' is missing before {a.digits}"
        if limit and limits in ({"most"}, {"least"}) and limit not in limits:
            yield f"{a.digits} is a limit in the other direction"
        negative = [_NEGATIVE.search(quote[: one.start]) for one in same]
        if negative and all(negative) and not (a.negative or wording.MINUS.search(sentence)):
            yield f"{a.digits} is negative in the quote"
    yield from _exchanged(sentence, claimed, quote, printed, pairs)
    for one, other in (wording.EXPLICIT_LIMITS, wording.EXPLICIT_LIMITS[::-1]):
        if (word := one.search(sentence)) and not one.search(quote) and other.search(quote):
            yield f"{word[0]!r} is the opposite limit"
    yield from _negation(sentence, quote)
    if {wording.direction(sentence), wording.direction(quote)} == {"up", "down"}:
        yield "the quote says the opposite direction"


def _unit_of(a: Amount) -> str:
    names = {3: "thousand", 6: "million", 9: "billion", 12: "trillion"}
    return " ".join((a.currency, names.get(a.scale or 0, ""), "%" if a.percent else "")).strip()


def _role(text: str, a: Amount) -> str:
    """The number is the size of a "change", or the "level" after it, or neither is clear."""
    front = re.sub(r"[-–(]?\s*(?:HUF|EUR|USD|[€$])?\s*[-–+(]*$", "", text[: a.start])  # noqa: RUF001
    change = rf"\b{wording.CHANGED}\b(?:(?!\bthan\b)[^.;,]){{0,60}}?\b(?:by|of)(?: \w+)?\s*$"
    behind = rf"(?:/\w+)?\s*(?:\([^)]*\)\s*)?{wording.CHANGED}\b(?!\s+(?:than|to)\s*{_NO_YEAR})"
    if re.search(change, front, re.I) or re.match(behind, text[a.end :], re.IGNORECASE):
        return "change"
    level = r"\b(?:to|at|reach\w*|amount\w* to|total\w*|was|were|is)\s*$"
    return "level" if re.search(level, front, re.IGNORECASE) else ""


def _role_problem(sentence: str, a: Amount, quote: str, same: Sequence[Amount]) -> Iterator[str]:
    """ "HUF 7.4 billion down on the year before" became "EBITDA was HUF 7.4 billion"."""
    said, real = _role(sentence, a), {_role(quote, one) for one in same}
    if real == {"change"} and said != "change" and not _CHANGED.search(sentence):
        yield f"{a.digits} is the size of a change in the quote, not an amount"
    if real == {"change"} and said == "level":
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


def _exchanged(
    sentence: str,
    claimed: Sequence[Amount],
    quote: str,
    printed: Sequence[Amount],
    pairs: Sequence[tuple[Amount, list[Amount]]],
) -> Iterator[str]:
    """Two numbers of one quote, each given for what the other one is."""
    single = [(a, same[0]) for a, same in pairs if len(same) == 1]
    for (a, p), (b, q) in combinations(single, 2):
        if a.number == b.number or a.percent != b.percent or a.currency != b.currency:
            continue
        years = [year_of(sentence, one, claimed) for one in (a, b)]
        if None not in years and years[0] != years[1]:
            continue  # the check of the years has settled it
        said_a, said_b = (_around(sentence, one, claimed) for one in (a, b))
        real_a, real_b = (_around(quote, one, printed) for one in (p, q))
        only_a, only_b = said_a - said_b, said_b - said_a
        straight = len(only_a & real_a) + len(only_b & real_b)
        crossed = len(only_a & real_b) + len(only_b & real_a)
        if crossed - straight >= 2 or (crossed and not straight and only_a and only_b):
            yield f"{a.digits} and {b.digits} are exchanged"


def _around(text: str, a: Amount, others: Sequence[Amount]) -> set[str]:
    """The words of the part of a sentence that has this number."""
    before = max((one.end for one in others if one.end <= a.start), default=0)
    after = min((one.start for one in others if one.start >= a.end), default=len(text))
    parts = r"[;,]|\band\b|\bwhile\b"
    front, behind = re.split(parts, text[before : a.start]), re.split(parts, text[a.end : after])
    return stems(f"{front[-1]} {behind[0]}") - _MONTHS


def _negation(sentence: str, quote: str) -> Iterator[str]:
    """ "Not expected" may not become "expected", even if there is another "not"."""
    one, other = wording.has_not(sentence), wording.has_not(quote)
    ended = one and re.search(r"\bno longer\b", sentence) and _ENDED.search(quote)
    if (one and not other and not ended) or (
        other and not one and wording.is_negated(quote, sentence)
    ):
        yield f"{one or other!r} is only in one of quote and sentence"
    for text, opposite in ((quote, sentence), (sentence, quote)):
        negated, also = (
            {stem for word in wording.NEGATED.findall(one) for stem in stems(word)}
            for one in (text, opposite)
        )
        said, own = (stems(wording.NEGATED.sub(" ", one)) for one in (opposite, text))
        no_after = {s for word in re.findall(r"(\w+) no\b", opposite) for s in stems(word)}
        for stem in sorted((negated & said) - also - own - no_after):
            yield f"{stem!r} is negated in only one of quote and sentence"


# Both


def _in_general(finding: Finding) -> Iterator[str]:
    sentence, quote = finding.sentence, finding.quote
    around = f"{quote} {finding.passage.section}"
    if (word := wording.MEANING.search(sentence)) and not wording.MEANING.search(quote):
        yield f"{word[0]!r} adds a meaning that the quote does not have"
    yield from _segment(finding)
    yield from _cause(finding)
    said = [one for one in _PLACES if one.search(sentence)]
    if (
        said
        and any(one.search(quote) for one in _PLACES)
        and not any(one.search(around) for one in said)
    ):
        yield "the quote is about another country"
    if (word := wording.SUM.search(sentence)) and not wording.SUM.search(around):
        is_row = len(tables.cells(quote)[1]) > 1 and "total" in finding.passage.text.casefold()
        in_total = word[0].casefold() in ("in total", "altogether")
        is_total = in_total and (is_row or "total" in around.casefold())
        if not is_total:
            yield f"{word[0]!r} is a calculation that the quote does not have"
    yield from _additions(finding)


def _segment(finding: Finding) -> Iterator[str]:
    """The EBITDA of a segment may not be given as that of the group."""
    sentence, passage = finding.sentence.casefold(), finding.passage
    if not amounts(sentence) or not _OF_A_SEGMENT.search(sentence):
        return
    around = f"{passage.section} {passage.text}".casefold()
    said = [segment for segment in SEGMENTS if segment.casefold() in sentence]
    for segment in said:
        if segment.casefold() not in around:
            yield f"the passage does not speak of {segment}"
    label, values = tables.cells(finding.quote)
    is_named = values and (stems(label) - _GENERAL) & stems(sentence)
    for segment in SEGMENTS[:5]:
        about = re.search(rf"\b{segment}\b", f"{finding.quote} {passage.section}", re.IGNORECASE)
        if about and not said and not is_named:
            yield f"this is about {segment}"
    division = re.search(r"\b(\w+) (?:business )?division\b", finding.passage.section)
    group = rf"\b{passage.company}(?: group)?['’]s\b"  # noqa: RUF001
    is_said = said or is_named or (division and division[1].casefold() in sentence)
    is_plain = values and not stems(label) - _GENERAL
    if division and is_plain and not is_said and re.search(group, sentence, re.IGNORECASE):
        yield f"this is about {division[1]}"


def _cause(finding: Finding) -> Iterator[str]:
    """A reason has to be in the quote, for the same thing."""
    sentence, quote = finding.sentence, finding.quote
    if not (word := wording.CAUSE.search(sentence)):
        return
    if not wording.CAUSE_IN_QUOTE.search(quote):
        yield f"{word[0]!r} gives a cause that the quote does not give"
        return
    company = stems(finding.passage.company)
    parts = [stems(sentence[: word.start()]) - company, stems(sentence[word.end() :]) - company]
    known = stems(f"{quote} {finding.passage.section}")
    clauses = [stems(clause) for clause in _CLAUSE.split(quote)]
    places = [max(range(len(clauses)), key=lambda n: len(clauses[n] & part)) for part in parts]
    effect, cause = (clauses[place] for place in places)
    is_apart = len(effect & parts[0]) > len(cause & parts[0]) and len(cause & parts[1]) > len(
        effect & parts[1]
    )
    is_new = any(len(part - known) > max(1, len(part) / 2) for part in parts)
    if (places[0] != places[1] and is_apart) or is_new:
        yield f"{word[0]!r} connects things that the quote does not connect"


def _additions(finding: Finding) -> Iterator[str]:
    """A superlative, a number in words, or a whole clause that the quote does not have."""
    sentence, section = finding.sentence, finding.passage.section
    around = f"{finding.quote} {section}".casefold()
    for word in wording.SUPERLATIVE.findall(sentence):
        first = word.casefold().split()[0]
        same = next((group for group in wording.SAME_SUPERLATIVE if first in group), (first,))
        if not any(one in around for one in same):
            yield f"{word!r} is not in the quote"
    for word, digit in wording.NUMBER_WORDS.items():
        said = re.search(rf"\b{word}\b", sentence, re.IGNORECASE)
        if said and not re.search(rf"\b(?:{word}|{digit})\b", around):
            yield f"{word!r} is not in the quote"
    known_months = set(wording.MONTH.findall(f"{section} {finding.passage.text}"))
    for month in set(wording.MONTH.findall(sentence)) - known_months:
        yield f"{month} is not in the quote"
    known = stems(f"{around} {finding.passage.company}")
    clauses = re.split(
        r",\s+(?=(?:and|which|with|in line|as|while|but|because|so|making|including|contribut\w+"
        r"|leading|resulting)\b)|\band to\b|\bwith a\b",
        sentence,
    )
    for clause in clauses[1:]:
        own = stems(wording.MOVE.sub(" ", clause))
        if len(own - known) > 1 and len(own - known) > 0.6 * len(own) and not amounts(clause):
            yield f"{' '.join(clause.split())[:60]!r} is not in the quote"


def _physical_units(finding: Finding, printed: Sequence[str]) -> Iterator[str]:
    """Tonnes for kilotonnes, or GWh for TJ."""
    found = re.findall(_PHYSICAL_UNIT, "\n".join(printed), re.IGNORECASE)
    known = {_PHYSICAL[unit.casefold()] for unit in found}
    for unit in re.findall(rf"\d\s*({_PHYSICAL_UNIT})", finding.sentence, re.IGNORECASE):
        if known and _PHYSICAL[unit.casefold()] not in known:
            yield f"the quote does not say {unit}"
