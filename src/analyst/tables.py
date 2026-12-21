"""Reads a row of a table in a passage: its name, and which year and unit each number has.

The text of a PDF has no columns. Code takes a row as understood only if the header above it names
as many columns as the row has numbers, or if the numbers show it themselves: this year, last
year, the difference and the percentage. For all others it says so, and nothing is concluded.
"""

import re
from collections.abc import Sequence
from decimal import Decimal
from itertools import pairwise
from typing import Literal, NamedTuple

Kind = Literal["value", "change", "percent", "part", "total"]

_CELL = re.compile(r"\(?[-+]?\d[\d.,]*(?:/[-+]?\d[\d.,]*)?\)?%?|[-–]|[nN]\.?/?[aA]\.?")  # noqa: RUF001
_COLUMN = re.compile(
    r"(?P<percent>(?:Ch(?:ange)?\.?|YoY(?:\s+Ch\.?)?)\s*%|(?<!\S)%)"
    r"|(?P<change>\bChange\b|\bDifference\b)|(?<![\d,/])(?P<year>20\d\d)(?![\d,/-])",
    re.IGNORECASE,
)
_NOT_A_NAME = re.compile(
    r"\b(?:FY|full year|\d{1,2}\s+(?:Jan|Mar|Jun|Sep|Dec)\w*|\d\d\.\d\d\.?|as (?:at|of)|at|on"
    r"|restated|HUF|EUR|USD|million|billion|mn|bn|in|actual)\b|[().,*]",
    re.IGNORECASE,
)
_UNIT = re.compile(
    r"\b(?:HUF|EUR|USD)\s*(?:thousand|million|billion|mn|bn|/\s?\w+)?\b"
    r"|\((?:%|percentage|kt|GWh|TWh|TJ|MW|pcs|mboepd|tonnes?|kilotons?)\)",
    re.IGNORECASE,
)
_MONTH = re.compile(r"Jan(?:uary)?|Mar(?:ch)?|June?|Sep(?:tember)?|Dec(?:ember)?")
_DATE = re.compile(r"\b(?P<day>1|31)\s+(?:Jan|Dec)(?:uary|ember)?\s+(?P<year>20\d\d)$")
_YEAR = re.compile(r"\b20\d\d\b")
_STOCK = re.compile(  # what a company has on a day; other rows of such a table are movements
    r"\b(?:closing|opening|balance|gross|accumulated|net book value|carrying|of which)\b", re.I
)
_LONGEST_HEADER = 70  # letters


class Column(NamedTuple):
    kind: Kind
    year: int  # 0 if no line above says it


class Unit(NamedTuple):
    currency: str
    scale: str


class Row(NamedTuple):
    label: str
    cells: tuple[str, ...]
    columns: tuple[Column, ...]  # empty if code does not understand them
    above: tuple[str, ...]  # title, unit and years, as printed above the table
    has_header: bool  # the years above are those of the columns
    blocks: tuple[Unit, ...]  # if the columns are printed once in HUF and once in USD
    line: int  # of the passage

    @property
    def numbers(self) -> list[Decimal]:
        return [value for cell in self.cells if (value := number(cell)) is not None]

    @property
    def by_year(self) -> dict[int, Decimal]:
        """The value of each year, the oldest first."""
        found: dict[int, Decimal] = {}
        for column, cell in zip(self.columns, self.cells, strict=False):
            if column.kind == "value" and (value := number(cell)) is not None:
                found.setdefault(column.year, value)
        return dict(sorted(found.items()))


def cells(line: str) -> tuple[str, tuple[str, ...]]:
    """The name of a row and its numbers, which stand at the end."""
    words = line.split()
    found: list[str] = []
    while words and _CELL.fullmatch(words[-1]):
        found.append(words.pop())
    is_date = words and re.fullmatch(rf"FY|{_MONTH.pattern}", words[-1])
    if is_date and found and _YEAR.fullmatch(found[-1]):
        words.append(found.pop())  # "Balance at 31 December 2025"
    is_year = len(found) > 1 and _YEAR.fullmatch(found[-1]) and not found[-2].startswith("20")
    if not words and is_year:
        words.append(found.pop())  # losses by the year in which they expire: "2028 887,261 924,647"
    return " ".join(words), tuple(reversed(found))


def number(cell: str) -> Decimal | None:
    """The value of a cell. Brackets mean minus."""
    digits = re.sub(r"[^\d.]", "", cell).strip(".")
    if not digits or digits.count(".") > 1 or "/" in cell:
        return None
    return -Decimal(digits) if cell.startswith(("(", "-", "–")) else Decimal(digits)  # noqa: RUF001


def read(text: str, line: str, year: int, first: int = 0) -> Row | None:
    """Find the row in a passage of the report for this year. None if it is no row of a table.

    One row can stand in two tables of a passage. Then the one from this line on is meant.
    """
    label, values = cells(line)
    is_text = len(values) == 1 and re.search(r"[.!?;:]$|[.!?]\s+[A-Z]", label)
    if not label or not values or is_text:
        return None
    lines = text.splitlines()
    wanted = " ".join(line.split())
    places = [n for n, other in enumerate(lines) if " ".join(other.split()) == wanted]
    if not places:
        return None
    place = next((n for n in places if n >= first), places[0])
    columns, above = _header(lines[:place])
    half = len(columns) // 2
    if len(columns) == 2 * len(values) and columns[:half] == columns[half:]:
        columns = columns[:half]  # a ratio has no second value in USD
    has_header = len(columns) == len(values)
    blocks: tuple[Unit, ...] = ()
    if has_header and len(set(columns)) < len(columns):
        blocks = _two_currencies(lines[:place])
        if not blocks:  # several companies or assets side by side
            has_header = False
    if not has_header:
        columns = _shown_by_numbers(values, year, _year_above(lines, place))
        if len(columns) == 6 and columns[0].kind == "value":  # the last three are in USD
            blocks = _two_currencies(lines[:place]) or (
                Unit("HUF", "billion"), Unit("USD", "million"),
            )  # fmt: skip
    if not columns:
        columns = _like_the_others(lines, len(values), year)
    return Row(label, values, columns, above, has_header, blocks, place)


def _like_the_others(lines: Sequence[str], width: int, year: int) -> tuple[Column, ...]:
    """The columns that the numbers of other rows show: "net gearing 14.9% 14.0% n.a."."""
    rows = [values for line in lines if len(values := cells(line)[1]) == width]
    known = [found for row in rows if (found := _shown_by_numbers(row, year, 0))]
    is_clear = len(set(known)) == 1 and known[0][0].kind == "value"
    return known[0] if is_clear else ()


def _year_above(lines: Sequence[str], place: int) -> int:
    """The year of a table that is all about one, or 0.

    Between "at 1 January 2025" and "at 31 December 2025" stand the movements of 2025. The next
    ones, below "at 31 December 2025", belong to 2026 if there is another balance below them.
    """
    label = cells(lines[place])[0]
    if place and re.search(r"\bat (?:1|31)$", lines[place - 1]):  # a date over two lines
        label = f"{lines[place - 1]} {label}"
    if own := _DATE.search(label) or re.search(r"\bFY\s*(?P<year>20\d\d)\b", label):
        return int(own["year"])
    for line in reversed(lines[:place]):
        if date := _DATE.search(cells(line)[0]):
            year = int(date["year"])
            later = any(
                (below := _DATE.search(cells(other)[0])) and int(below["year"]) > year
                for other in lines[place:]
            )
            is_movement = date["day"] == "31" and later and not _STOCK.search(label)
            return year + is_movement
        years = {int(year) for year in _YEAR.findall(line)}
        if years and len(line) < 2 * _LONGEST_HEADER and not line.rstrip().endswith("."):
            return years.pop() if len(years) == 1 else 0
    return 0


def _two_currencies(lines: Sequence[str]) -> tuple[Unit, ...]:
    """MOL prints its key figures in HUF, and then once more in USD."""
    for line in reversed(lines):
        found = re.findall(r"\b(HUF|USD|EUR)\s+(billion|million|bn|mn)", line)
        if len(found) == 2 and len(line) < 50:
            return tuple(Unit(*one) for one in found)
    return ()


def _header(lines: Sequence[str]) -> tuple[tuple[Column, ...], tuple[str, ...]]:
    """The nearest line above that is made of years, and the lines that belong to it."""
    for n in range(len(lines) - 1, -1, -1):
        found = list(_COLUMN.finditer(lines[n]))
        if not any(one["year"] for one in found):
            continue
        name = _NOT_A_NAME.sub(" ", lines[n][: found[0].start()]).strip()
        between = "".join(lines[n][a.end() : b.start()] for a, b in pairwise(found))
        rest = _NOT_A_NAME.sub(" ", between + lines[n][found[-1].end() :]).split()
        if rest or len(name) > _LONGEST_HEADER or re.search(r"[.;:]\s|\d|\bdue$", name):
            continue  # running text, or a row such as "bond due 2026 78 72"
        years = [int(one["year"]) for one in found if one["year"]]
        columns, last = [], years[0]
        for one in found:
            last = int(one["year"]) if one["year"] else max(years)
            kind: Kind = "percent" if one["percent"] else "change" if one["change"] else "value"
            columns.append(Column(kind, last))
        return tuple(columns), (*_title(lines[:n]), lines[n], *_below(lines[n + 1 :], len(found)))
    return (), ()


def _title(lines: Sequence[str]) -> list[str]:
    """The unit and the title above a header, but not the end of a sentence."""
    found: list[str] = []
    for line in reversed(lines[-3:]):
        is_text = line[:1].islower() or line.rstrip().endswith((".", ",", ";"))
        if len(line) >= _LONGEST_HEADER or cells(line)[1] or is_text:
            break
        found.insert(0, line)
        if not _UNIT.search(line):
            break
    return found


def _below(lines: Sequence[str], columns: int) -> list[str]:
    """A second line of the header, such as "Disclosed Adjusted"."""
    words = lines[0].split() if lines else []
    return [lines[0]] if len(words) == columns > len(set(words)) and not cells(lines[0])[1] else []


def _is_sum(values: Sequence[Decimal]) -> bool:
    """The last one is the sum of the others. If there are many, each may be rounded."""
    *parts, total = values
    unit = Decimal(1).scaleb(min(int(value.as_tuple().exponent) for value in values))
    room = unit * len(parts) / 2 if len(parts) > 3 else 0
    return abs(sum(parts) - total) <= room


def _shown_by_numbers(values: Sequence[str], year: int, above: int) -> tuple[Column, ...]:
    """This year, last year, the difference, the percentage: the sums show which is which."""
    found = [number(cell) for cell in values]
    amounts = [value or Decimal(0) for value in found]
    if len(found) > 2 and amounts[-1] and _is_sum(amounts):
        # What the others are is not known, but the last one is their sum.
        return (*(Column("part", above) for _ in found[:-1]), Column("total", above))
    if len(found) == 6:
        first, second = (_shown_by_numbers(part, year, 0) for part in (values[:3], values[3:]))
        return first + second if first == second else ()
    if len(found) not in (3, 4) or None in found[:2] or not found[0] or not found[1]:
        return ()
    new, old, percent = found[0], found[1], found[-1]
    moved = (new - old) / abs(old) * 100
    if percent is None or abs(abs(moved) - abs(percent)) > 1:
        return ()
    if len(found) == 4 and found[2] != new - old:
        return ()
    start = (Column("value", year), Column("value", year - 1))
    end = (Column("percent", year),)
    return start + ((Column("change", year),) if len(found) == 4 else ()) + end
