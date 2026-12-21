"""Reads a row of a table in a passage: its name, and which year and unit each number has.

The text of a PDF has no columns. Code takes a row as understood only if the header above it names
as many columns as the row has numbers, or if the numbers show it themselves: this year, last
year, the difference and the percentage. For all others it says so, and nothing is concluded.
"""

import re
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
    r"\b(?:FY|full year|\d{1,2}\s+\w+|\d\d\.\d\d\.?|as (?:at|of)|at|on|restated|HUF|EUR|USD|million"
    r"|billion|mn|bn|in|actual)\b|[().,*]",
    re.IGNORECASE,
)
_UNIT = re.compile(
    r"\b(?P<currency>HUF|EUR|USD)\s*(?P<scale>thousand|million|billion|mn|bn|/\s?\w+)?\b"
    r"|\((?P<other>%|percentage|kt|GWh|TWh|TJ|MW|pcs|mboepd|tonnes?|kilotons?)\)",
    re.IGNORECASE,
)


_BALANCE = re.compile(r"\b(?P<day>1|31)\s+(?:January|December)\s+(?P<year>20\d\d)$")
_MONTH = re.compile(r"January|March|June|September|December")


class Column(NamedTuple):
    kind: Kind
    year: int


class Unit(NamedTuple):
    currency: str
    scale: str


class Row(NamedTuple):
    label: str
    cells: tuple[str, ...]
    columns: tuple[Column, ...]  # empty if code does not understand them
    title: str  # of the table, or of the part of it
    above: tuple[str, ...]  # the printed lines that belong to the row: title, unit, years
    blocks: tuple[Unit, ...]  # if the columns are printed once in HUF and once in USD
    line: int  # of the passage


def cells(line: str) -> tuple[str, tuple[str, ...]]:
    """The name of a row and its numbers, which stand at the end."""
    words = line.split()
    found: list[str] = []
    while words and _CELL.fullmatch(words[-1]):
        found.append(words.pop())
    if words and found and _MONTH.fullmatch(words[-1]):
        words.append(found.pop())  # "Balance at 31 December 2025"
    return " ".join(words), tuple(reversed(found))


def number(cell: str) -> Decimal | None:
    """The value of a cell. Brackets mean minus."""
    digits = re.sub(r"[^\d.]", "", cell).strip(".")
    if not digits or digits.count(".") > 1 or "/" in cell:
        return None
    return -Decimal(digits) if cell.startswith(("(", "-", "–")) else Decimal(digits)  # noqa: RUF001


def read(text: str, line: str, year: int) -> Row | None:
    """Find the row in a passage of the report for this year. None if it is no row of a table."""
    label, values = cells(line)
    is_text = len(values) == 1 and re.search(r"[.!?;:]$|[.!?]\s+[A-Z]", label)
    if not label or not values or is_text:
        return None
    lines = text.splitlines()
    wanted = " ".join(line.split())
    places = [n for n, other in enumerate(lines) if " ".join(other.split()) == wanted]
    if not places:
        return None
    header, title, above = _header(lines[: places[0]])
    columns = header if len(header) == len(values) else ()
    blocks: tuple[Unit, ...] = ()
    if len(set(columns)) < len(columns):
        blocks = _two_currencies(lines[: places[0]])
        if not blocks:
            columns = ()  # several companies or assets side by side
    if not columns:
        columns = _shown_by_numbers(values, _year_of_movement(lines, places[0]) or year)
        if (
            len(columns) == 6 and columns[0].kind == "value"
        ):  # this year, last year, percent, and the same again in USD
            blocks = _two_currencies(lines[: places[0]]) or (
                Unit("HUF", "billion"), Unit("USD", "million"),
            )  # fmt: skip
    return Row(label, values, columns, title, above, blocks, places[0])


def _year_of_movement(lines: list[str], place: int) -> int | None:
    """The year between two balances: "at 1 January 2024", movements, "at 31 December 2024"."""
    if own := _balance(lines[place]):
        return int(own["year"])
    for line in reversed(lines[:place]):
        if found := _balance(line):
            return int(found["year"]) + (found["day"] == "31")
    return None


def _balance(line: str) -> re.Match[str] | None:
    label, values = cells(line)
    return _BALANCE.search(label) if len(values) > 1 and len(label) < 70 else None


def _two_currencies(lines: list[str]) -> tuple[Unit, ...]:
    """MOL prints its key figures in HUF, and then once more in USD."""
    for line in reversed(lines):
        found = re.findall(r"\b(HUF|USD|EUR)\s+(billion|million|bn|mn)", line)
        if len(found) == 2 and len(line) < 50:
            return tuple(Unit(*one) for one in found)
    return ()


def _header(lines: list[str]) -> tuple[tuple[Column, ...], str, tuple[str, ...]]:
    """The nearest line above that is made of years, with the name that stands before them."""
    for n in range(len(lines) - 1, -1, -1):
        found = list(_COLUMN.finditer(lines[n]))
        if not any(one["year"] for one in found) or _balance(lines[n]):
            continue
        name = _NOT_A_NAME.sub(" ", lines[n][: found[0].start()]).strip()
        between = "".join(lines[n][a.end() : b.start()] for a, b in pairwise(found))
        rest = _NOT_A_NAME.sub(" ", between + lines[n][found[-1].end() :]).split()
        if rest or len(name) > 70 or re.search(r"[.;:]\s", name):  # running text
            continue
        years = [int(one["year"]) for one in found if one["year"]]
        columns, last = [], years[0]
        for one in found:
            last = int(one["year"]) if one["year"] else max(years)
            kind: Kind = "percent" if one["percent"] else "change" if one["change"] else "value"
            columns.append(Column(kind, last))
        before = lines[n - 1] if n and len(lines[n - 1]) < 70 else ""
        title = name or ("" if _UNIT.search(before) or cells(before)[1] else before.strip())
        above = [lines[n]]
        for line in reversed(lines[max(0, n - 3) : n]):
            if len(line) >= 70 or cells(line)[1]:
                break
            above.insert(0, line)
            if not _UNIT.search(line):  # the title
                break
        return tuple(columns), title, tuple(above)
    return (), "", ()


def _shown_by_numbers(values: tuple[str, ...], year: int) -> tuple[Column, ...]:
    """This year, last year, the difference, the percentage: the sums show which is which."""
    found = [number(cell) for cell in values]
    amounts = [value or Decimal(0) for value in found]
    if len(found) > 3 and amounts[-1] and sum(amounts[:-1]) == amounts[-1]:
        # What the others are is not known, but the last one is their sum.
        return (*(Column("part", year) for _ in found[:-1]), Column("total", year))
    if len(found) == 6:
        first, second = (_shown_by_numbers(half, year) for half in (values[:3], values[3:]))
        return first + second if first == second else ()
    if len(found) not in (3, 4) or None in found[:2] or not found[0] or not found[1]:
        return ()
    new, old = found[0], found[1]
    percent = found[-1]
    moved = (new - old) / abs(old) * 100
    if percent is None or abs(abs(moved) - abs(percent)) > 1:
        return ()
    if len(found) == 4 and found[2] != new - old:
        return ()
    start = (Column("value", year), Column("value", year - 1))
    end = (Column("percent", year),)
    return start + ((Column("change", year),) if len(found) == 4 else ()) + end
