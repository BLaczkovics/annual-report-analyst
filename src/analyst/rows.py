"""Checks a sentence about rows of a table: year, sign, unit, name and direction."""

import re
from collections.abc import Iterator, Sequence
from decimal import Decimal

from analyst import tables, wording
from analyst.amounts import (
    YEAR,
    Amount,
    amounts,
    currency_of,
    is_compared,
    is_near,
    is_rounded,
    is_start,
    scale_of,
    with_years,
    year_of,
)
from analyst.prose import CHANGED, against_itself, near, role
from analyst.tables import Column, Row
from analyst.types import Finding, Passage
from analyst.wording import stems

_PHYSICAL = r"kt|GWh|TWh|MWh|TJ|MW|GW|pcs|mboepd|mcm|bcm|tonnes|kilotonnes|kilotons"
_PRINTED_UNIT = re.compile(
    rf"\b(?P<currency>HUF|EUR|USD|CZK|CNY)\b|(?P<physical>\b(?:{_PHYSICAL})\b)|\((?P<percent>%)\)"
)
_SCALE = re.compile(r"thousand|million|billion|\bmn\b|\bbn\b")
_RESULT = re.compile(r"profit|gain|income|result|EBITDA|cash flow", re.IGNORECASE)
_COST = re.compile(r"cost|expens|loss", re.IGNORECASE)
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
# A row with one of these words in its name is not named without it.
_NEEDED = tuple(
    (re.compile(printed, re.IGNORECASE), re.compile(said, re.IGNORECASE))
    for printed, said in (
        (r"\bassociates?\b", r"associate|joint"),
        (r"\boperati\w+", r"operati\w+|\bEBIT\b"),
        (r"\binvesting\b", r"\binvest"),
        (r"\bfinancing\b", r"\bfinanc"),
        (r"\bbefore tax", r"before (?:income )?tax|pre-?tax"),
        (r"\bafter tax", r"after (?:income )?tax|post-?tax|\bnet\b"),
        (r"\bnon-?\s?current\b(?!.*held for sale)", r"non-?\s?current|long-?\s?term"),
        (
            r"(?<!non-)(?<!non)(?<!non )\bcurrent\b(?! (?:period|year))",
            r"(?<!non-)\bcurrent\b|short-?\s?term",
        ),
        (r"\bnon-?\s?fuel\b", r"non-?\s?fuel"),
    )
)
_THINGS = tuple(
    re.compile(words, re.IGNORECASE)
    for words in (
        r"\bprofits?\b|\bloss(?:es)?\b|\bincome\b|\bresult|\bgains?\b|earning",
        r"\bcosts?\b|expens|\bcharge",
        r"\brevenues?\b|\bsales\b|\bsold\b|turnover",
        r"\bassets?\b",
        r"\bliabilit|\bdebts?\b|borrowing|\bloans?\b|\bbonds?\b",
        r"\bequity\b",
        r"\bcash\b",
        r"\breceivables?\b",
        r"\bprovisions?\b",
        r"\bdividends?\b",
        r"\binventor",
    )
)


def problems(finding: Finding, rows: Sequence[Row]) -> Iterator[str]:
    """Each number of the sentence has to belong to a row that the sentence names."""
    passage = finding.passage
    sentence = with_years(finding.sentence, passage.year)
    for row in rows:  # "losses that expire in 2028" names the row, not the year of the number
        if YEAR.fullmatch(row.label):
            sentence = re.sub(rf"(?:\b(?:in|by|until)\s+)?\b{row.label}\b", "", sentence)
    claimed = amounts(sentence)
    rows = [_in_currency(row, sentence, claimed) for row in rows]
    in_labels = [one.number for row in rows for one in amounts(row.label)]  # "5% decrease"
    known = {a.start for a in claimed if a.number in in_labels}
    first_reasons: list[str | None] = []
    for row in rows:
        own = [a for a in claimed if any(is_cell(a, value) for value in row.numbers)]
        known |= {a.start for a in own}
        if own or len(rows) == 1 or (not claimed and stems(row.label) & stems(sentence)):
            first_reasons.append(next(_about_row(sentence, own, claimed, row, passage), None))
    for a in claimed:
        if a.start not in known and not any(_is_worked_out(sentence, a, row) for row in rows):
            yield f"{a.digits} is not in the quote"
    if claimed and None in first_reasons:  # the same number can stand in several rows
        first_reasons = []
    yield from filter(None, first_reasons)
    yield from against_itself(sentence, claimed)
    if claimed and len(rows) > 1:
        yield from _exchanged(sentence, claimed, rows)


def _about_row(
    sentence: str, own: Sequence[Amount], claimed: Sequence[Amount], row: Row, passage: Passage
) -> Iterator[str]:
    if not row.numbers and not wording.has_not(sentence):
        yield "there is no number in the row"
    if own and not row.columns and len(set(row.cells)) > 1:
        yield "the table does not show which column this is"
        return
    columns = row.columns or (Column("value", passage.year),) * len(row.cells)
    for a in own:
        places = [
            (column, value)
            for column, cell in zip(columns, row.cells, strict=True)
            if (value := tables.number(cell)) is not None and is_cell(a, value)
        ]
        yield from _year(sentence, a, claimed, places, passage)
        yield from _sign(sentence, a, places[0], row)
        yield from _unit(sentence, a, places, row, passage)
        yield from _size_of_change(sentence, a, places, row)
    yield from _direction(sentence, own, row)
    yield from _negation(sentence, own, row)
    yield from _name(sentence, own, row, passage)


def _in_currency(row: Row, sentence: str, claimed: Sequence[Amount]) -> Row:
    """The half of a row in HUF or in USD, if the sentence is about one of them."""
    if not row.blocks:
        return row
    half = len(row.cells) // 2
    parts = (row.cells[:half], row.cells[half:])
    said = {a.currency for a in claimed if a.currency}
    if len(said) > 1:
        return row
    found = [
        sum(any(is_cell(a, value) for value in map(tables.number, part) if value) for a in claimed)
        for part in parts
    ]
    n = 1 if found[1] > found[0] else 0
    for k, unit in enumerate(row.blocks):
        if unit.currency in said:
            n = k
    if not found[n] and found[1 - n]:  # the check of the unit says what is wrong
        return row
    return row._replace(cells=parts[n], columns=row.columns[:half], blocks=(row.blocks[n],))


def is_cell(a: Amount, value: Decimal) -> bool:
    """Tables are in millions as a rule, and sentences often in billions."""
    value = abs(value)
    in_next_scale = a.scale in (9, 12) and value >= 100 and is_rounded(a.number, value / 1000)
    in_trillions = a.scale == 12 and is_rounded(a.number, value / 1_000_000)
    is_rounded_off = value % 1 != 0 and is_near(a.number, value)
    return a.number == value or is_rounded_off or in_next_scale or in_trillions


def _is_worked_out(sentence: str, a: Amount, row: Row) -> bool:
    """A difference or a percentage that code can work out itself: "it fell by 1,049.7 billion"."""
    values = list(row.by_year.values())
    if len(values) != 2:
        return False
    old, new = values
    if not a.percent:
        return is_cell(a, new - old)
    return bool(old) and role(sentence, a) != "level" and abs(_percent(old, new) - a.number) <= 1


def _percent(old: Decimal, new: Decimal) -> Decimal:
    return abs((new - old) / old * 100)


def _year(
    sentence: str,
    a: Amount,
    claimed: Sequence[Amount],
    places: Sequence[tuple[Column, Decimal]],
    passage: Passage,
) -> Iterator[str]:
    if all(column.kind == "part" for column, _ in places):
        yield f"the table does not show what {a.digits} is a part of"
    years = {int(year) for year in YEAR.findall(sentence)}
    all_years = set(years)
    year = year_of(sentence, a, claimed)
    if year is None and is_start(sentence, a):
        return
    is_said = year is not None or len(years) == 1
    year = year or (years.pop() if len(years) == 1 else passage.year)
    for column, _ in places:
        is_base = column.kind in ("change", "percent") and column.year == year + 1
        is_said_so = is_compared(sentence, year) or column.year in all_years
        if column.year == year or (is_base and is_said_so):
            return
        if not column.year and not is_said:
            return
    real = places[0][0].year
    if real:
        yield f"{a.digits} is the number of {real}"
    else:
        yield f"the table does not show which year {a.digits} is of"


def _sign(sentence: str, a: Amount, place: tuple[Column, Decimal], row: Row) -> Iterator[str]:
    column, value = place
    if column.kind in ("change", "percent"):
        said = wording.direction(sentence)
        is_cost = any(number < 0 for number in row.numbers[:2])  # a cost of -5 after -4 has risen
        if said and value and not is_cost and said != ("up" if value > 0 else "down"):
            yield f"the sign of {a.digits} says the opposite"
        return
    says_loss, says_profit = (
        bool(words.search(sentence)) for words in (wording.LOSS, wording.PROFIT)
    )
    if value < 0 and not a.negative:
        label = wording.LOSS.sub("", row.label)
        if not wording.MINUS.search(label) and not wording.MINUS.search(sentence):
            yield f"{a.digits} is negative in the table"
        elif re.search(r"\bloss|\bgain", row.label, re.IGNORECASE):
            loss_first = re.match(r"\W*(?:net )?(?:\w+ )?\(gains?\)\s*/\s*loss", row.label, re.I)
            opposite = (says_loss, says_profit) if loss_first else (says_profit, says_loss)
            if opposite == (True, False):
                yield f"the sign of {a.digits} says the opposite"
        names_a_cost = re.search(r"loss|gain|liabilit|expens|cost|paid|payment", row.label, re.I)
        if says_profit and not says_loss and not names_a_cost:
            yield f"the sign of {a.digits} says the opposite"
    elif value > 0:
        is_result = _RESULT.search(row.label) and not re.search(
            r"\b(?:loss|income tax|tax expense)", row.label, re.IGNORECASE
        )
        only_gains = all(number >= 0 for number in row.numbers)
        if a.negative or (is_result and only_gains and says_loss):
            yield f"{a.digits} is not negative in the table"


def _unit(
    sentence: str,
    a: Amount,
    places: Sequence[tuple[Column, Decimal]],
    row: Row,
    passage: Passage,
) -> Iterator[str]:
    kinds = {column.kind for column, _ in places}
    around = " ".join((row.label, *row.above))
    if kinds == {"percent"}:
        if not a.percent:
            yield f"{a.digits} is a percentage"
        return
    if a.percent:
        own = [cell for cell in row.cells if (n := tables.number(cell)) and is_cell(a, n)]
        above = [line for line in row.above if not YEAR.search(line)]  # not of a column "Change %"
        is_share = r"%|\b(?:percent\w*|shares?|ratio|rate|margin|gearing|interest|stake)\b"
        if not re.search(is_share, " ".join((row.label, *own, *above)), re.IGNORECASE):
            yield f"{a.digits} is no percentage"
        return
    if a.is_count:
        return
    if row.blocks and a.currency:
        units = {unit.currency: scale_of(unit.scale) for unit in row.blocks}
        half = len(row.cells) // len(row.blocks)
        own = [
            row.blocks[n // half].currency
            for n, cell in enumerate(row.cells)
            if (value := tables.number(cell)) is not None and is_cell(a, value)
        ]
        if a.currency not in own:
            yield f"{a.digits} is not in {a.currency}"
        elif a.scale and a.scale != units[a.currency] + _shift(a, places):
            yield f"the scale of {a.digits} is another one"
        return
    yield from _currency(a, row, passage)
    is_large = a.currency and not a.scale and abs(places[0][1]) >= 1000
    if is_large and not re.search(r"\bper\b|/|EPS|price", around):
        yield f"the scale of {a.digits} is missing"
    if a.scale and a.scale - _shift(a, places) not in _scales(around, passage):
        yield f"the table does not give {a.digits} in this scale"


def _currency(a: Amount, row: Row, passage: Passage) -> Iterator[str]:
    """The unit next to the row counts, then the one above the table, then the passage."""
    if not a.currency:
        return
    for text in (row.label, *reversed(row.above)):
        if printed := {found.lastgroup: found[0] for found in _PRINTED_UNIT.finditer(text)}:
            if "currency" not in printed:
                yield f"{a.digits} is not in {a.currency}, but in {next(iter(printed.values()))}"
            elif a.currency not in text:
                yield f"{a.digits} is not in {a.currency}"
            return
    # Both companies report in HUF, so a table without a currency is in HUF.
    around = re.findall(r"HUF|EUR|USD|CZK|CNY|€|\$", f"{passage.section} {passage.text}")
    if a.currency not in {"HUF", *map(currency_of, around)}:
        yield f"the passage does not say {a.currency}"


def _shift(a: Amount, places: Sequence[tuple[Column, Decimal]]) -> int:
    """How much the scale of the sentence is above that of the table: 3 for billions."""
    if any(a.number == abs(value) for _, value in places):
        return 0
    return 3 if any(is_rounded(a.number, abs(value) / 1000) for _, value in places) else 6


def _scales(around: str, passage: Passage) -> list[int]:
    printed = _SCALE.findall(f"{around} {passage.section}")
    printed = (
        printed
        or re.findall(r"(?:HUF|USD|EUR) (thousand|million|billion|mn|bn)\b", passage.text)[:1]
    )
    if not printed and (passage.kind == "notes" or passage.company == "MVM"):
        return [6]  # what both state for all their tables
    return [scale_of(word) for word in printed]


def _size_of_change(
    sentence: str, a: Amount, places: Sequence[tuple[Column, Decimal]], row: Row
) -> Iterator[str]:
    column, value = places[0]
    said = role(sentence, a)
    if all(place.kind == "change" for place, _ in places) and (
        said == "level" or not CHANGED.search(sentence)
    ):
        yield f"{a.digits} is a change in the table, not an amount"
    is_effect = re.search(r"\bwould\b|\beffect\b", sentence)
    # A negative number can itself be a movement, or what something "would" do.
    is_level = value > 0 or (len(row.by_year) == 2 and not is_effect)
    is_amount = is_level and column.kind in ("value", "total") and "%" not in row.label
    if is_amount and said == "change" and not _is_worked_out(sentence, a, row):
        yield f"{a.digits} is an amount in the table, not the size of a change"


def _direction(sentence: str, own: Sequence[Amount], row: Row) -> Iterator[str]:
    """ "Rose", "improved" or "was stable", against the numbers of the row."""
    if len(row.by_year) < 2 or re.search(r"\d\s*%.*(?:increase|decrease|case)", row.label, re.I):
        return
    (_, old), (year, new) = list(row.by_year.items())[-2:]
    said, quality = wording.direction(sentence), wording.quality(sentence)
    years = {int(found) for found in YEAR.findall(sentence)}
    if (said or quality) and years == {year - 1} and not is_compared(sentence, year - 1):
        yield f"the change is that of {year}"
    if (steady := wording.STEADY.search(sentence)) and old and _percent(old, new) > 2:
        yield f"{steady[0]!r} does not fit the numbers of the row"
    if old == new:
        return
    # "Retail" is a row below the heading "EBITDA", and only the sentence says so.
    is_result = _RESULT.search(f"{row.label} {sentence}") and not _COST.search(row.label)
    if quality and (is_result or _COST.search(row.label)):
        is_better = new > old if is_result or new < 0 else new < old
        if quality != ("better" if is_better else "worse"):
            yield "the numbers of the row go the other way"
    if old * new < 0 and not is_result:
        return
    grown = abs(new) > abs(old)
    if old * new < 0 or any(a.negative for a in own):
        grown = new > old
    elif new < 0 and not wording.MINUS.search(f"{row.label} {sentence}"):
        grown = not grown
    if said and said != ("up" if grown else "down"):
        yield "the numbers of the row go the other way"


def _negation(sentence: str, own: Sequence[Amount], row: Row) -> Iterator[str]:
    """ "Did not fall", or "had no receivables" about a row with a number."""
    word = wording.has_not(sentence)
    if not word or word == "without" or wording.has_not(row.label):
        return
    moves = wording.MOVE.search(sentence) or wording.QUALITY.search(sentence)
    values = list(row.by_year.values()) or row.numbers
    if (moves and len(values) > 1 and values[0] != values[-1]) or (
        not own and values and values[-1] and not moves
    ):
        yield f"{word!r} does not fit the numbers of the row"


def _name(sentence: str, own: Sequence[Amount], row: Row, passage: Passage) -> Iterator[str]:
    """The sentence says what the row is about, and nothing that another row is about."""
    labels = [label for line in passage.text.splitlines() if (label := tables.cells(line)[0])]
    is_balance = re.match(r"\W*(?:(?:closing |opening )?balance\b|\d+% case)", row.label, re.I)
    words = _words(row.label)
    said = _words(sentence)
    wrong = f"the row is about {row.label!r}"
    if words and not is_balance and not words & said:
        yield wrong
    for printed, needed in _NEEDED:
        if printed.search(row.label) and not needed.search(sentence):
            yield wrong
        around = f"{row.label} {' '.join(row.above)} {passage.section}"
        is_other = printed.search(sentence) and not needed.search(around) and not words <= said
        if is_other and any(printed.search(one) and words & _words(one) for one in labels):
            yield wrong
    things, others = (
        [thing for thing in _THINGS if thing.search(text.replace("in profit or loss", ""))]
        for text in (row.label, sentence)
    )
    if things and others and not any(thing in things for thing in others):
        yield wrong
    if own and not words <= said:
        for line in passage.text.splitlines():
            label, values = tables.cells(line)
            other = _words(label)
            if values and len(other) > 1 and other <= said and len(other) > len(words & said):
                yield f"{own[0].digits} is not the number of {label!r}"
    if own and words <= {"total"} and _is_one_of_many(sentence, row, passage):
        yield f"the table does not show what {row.label!r} is the total of"
    yield from _heading(sentence, row, passage)
    yield from _measure(sentence, row)
    yield from _part_of_group(sentence, row, passage)


def _words(text: str) -> set[str]:
    """What names a row: its words, and small numbers such as those of "3-5 years"."""
    return stems(text) | set(re.findall(r"(?<![\d.,])\d{1,2}(?![\d.,%]|\s+(?:Jan|Dec))", text))


def _is_one_of_many(sentence: str, row: Row, passage: Passage) -> bool:
    if stems(" ".join(row.above)) & stems(sentence):  # it names the table
        return False
    lines = [tables.cells(line) for line in passage.text.splitlines()]
    return sum(bool(values) and label == row.label for label, values in lines) > 1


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


def _exchanged(sentence: str, claimed: Sequence[Amount], rows: Sequence[Row]) -> Iterator[str]:
    """The number of one row, given for what another row is about."""
    for a in claimed:
        words = near(sentence, a, claimed)
        own = [row for row in rows if any(is_cell(a, value) for value in row.numbers)]
        if not own or any(stems(row.label) <= words for row in own):
            continue
        for row in rows:
            if row not in own and stems(row.label) and stems(row.label) <= words:
                yield f"{a.digits} is not the number of {row.label!r}"
