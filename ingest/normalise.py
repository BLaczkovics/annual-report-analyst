"""Turn the cell texts of one statement page into figures with a year, a unit and a label.

Nothing is guessed. A cell, a row or a column that does not fit the rules is left out of the result
and named in `Table.problems`. The formats were collected from the real reports and are listed in
docs/evidence/T02/statements.md.
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal

Grid = Sequence[Sequence[str]]  # rows of cell texts; the first column holds the labels

SCALES = {"thousand": 10**3, "million": 10**6, "billion": 10**9}

_UNIT = re.compile(r"\(?\b(?:in )?([A-Z]{3}) (thousand|million|billion)\b\)?")
_PERIOD = re.compile(r"(?:31 Dec |31\.12\.)?(20\d\d)")  # both companies' year ends in December
_NOTES_HEADER = re.compile(r"Notes?(?: [IVX]+\.)?")
_NOTES_PART = re.compile(r"[IVX]+\.")  # the second line of the header "Note III."
_NOTES = re.compile(r"\d{1,2}\.?(?:, ?\d{1,2}\.?)*")  # 9 | 15, 18 | 28. | 1.,2.,3.

_WHOLE = r"(?:0|[1-9]\d{0,2}(?:,\d{3})*)"
_NUMBER = re.compile(rf"(?P<minus>[-\u2212])?(?P<digits>{_WHOLE}(?:\.\d\d?)?)")
_IN_PARENTHESES = re.compile(rf"\((?P<digits>{_WHOLE}(?:\.\d\d?)?)\)")
_STRAY_MARK = re.compile(r"(?<=,\d{3})[.,]$")
_NIL = {"-", "\N{EN DASH}", "\N{MINUS SIGN}"}


class UnreadableTable(Exception):
    """The years or the unit of the table are not stated in a known way."""


class UnreadableNumber(ValueError):
    """The text is not a number in a known format."""


@dataclass(frozen=True)
class Unit:
    currency: str
    scale: int


@dataclass(frozen=True)
class Figure:
    year: int
    value: Decimal  # in full units: 5 HUF million is 5000000
    printed: str
    unit: Unit
    marks: str  # what was removed from the printed text, such as a stray comma
    cell: tuple[int, int]  # row and column in the grid it was read from


@dataclass(frozen=True)
class Row:
    label: str
    marks: str  # the star of a footnote, if there was one
    figures: tuple[Figure, ...]


@dataclass(frozen=True)
class Table:
    years: tuple[int, ...]
    unit: Unit
    rows: tuple[Row, ...]
    headings: tuple[str, ...]  # lines without figures
    problems: tuple[str, ...]


@dataclass(frozen=True)
class _Line:
    row: int  # in the grid
    label: str
    cells: tuple[str, ...]  # one for each year, empty for a heading

    @property
    def has_figures(self) -> bool:
        return any(self.cells)


def parse_number(text: str) -> tuple[Decimal, str]:
    """Return the value and the stray mark that was removed, if any.

    Digits must be grouped by commas, and a point has one or two digits after it. This keeps out
    years, note numbers, two figures in one cell, and 1.234, which could mean two things.
    """
    text = text.strip()
    if text in _NIL:
        return Decimal(0), ""
    stray = _STRAY_MARK.search(text)
    number = text[: stray.start()] if stray else text
    if match := _IN_PARENTHESES.fullmatch(number):
        negative = True
    elif match := _NUMBER.fullmatch(number):
        negative = match["minus"] is not None
    else:
        raise UnreadableNumber(text)
    value = Decimal(match["digits"].replace(",", ""))
    return -value if negative else value, stray.group() if stray else ""


def parse_year(text: str) -> int | None:
    """Return the financial year of a column header such as 2024, 31 Dec 2024 or 31.12.2024."""
    match = _PERIOD.fullmatch(text.strip())
    return int(match[1]) if match else None


def read_table(grid: Grid) -> Table:
    """Read one page of a statement. Raise UnreadableTable if years or unit are not stated."""
    rows = [[" ".join(cell.split()) for cell in row] for row in grid]
    header, columns = _find_years(rows)
    years = tuple(columns.values())
    problems: list[str] = []

    # Docling can move the unit and the word "Notes" into the first row of figures.
    top = rows[: header + 2]
    unit = _take_unit(top)
    notes = _take_notes_header(top)

    lines = []
    for number, row in enumerate(rows[header + 1 :], start=header + 1):
        for column, cell in enumerate(row[1:], start=1):
            if not cell or column in columns or (column == notes and _NOTES.fullmatch(cell)):
                continue
            kind = "note column" if column == notes else f"column {column + 1}, without a year"
            problems.append(f"{row[0] or 'row without label'}: {cell!r} in {kind}")
        line = _Line(number, row[0], tuple(row[column] for column in columns))
        if line.label or line.has_figures:
            lines.append(line)

    labelled, headings = _join_labels(lines, problems)
    result = [_read_row(label, line, columns, unit, problems) for label, line in labelled]
    return Table(years, unit, tuple(result), tuple(headings), tuple(problems))


def _find_years(rows: list[list[str]]) -> tuple[int, dict[int, int]]:
    """Return the index of the header row, and the year of each column of figures."""
    for index, row in enumerate(rows):
        found = {
            column: year
            for column, cell in enumerate(row)
            if column > 0 and (year := parse_year(_UNIT.sub("", cell))) is not None
        }
        if found:
            if len(set(found.values())) != len(found):
                raise UnreadableTable(f"the same year stands above two columns: {row}")
            return index, found
    raise UnreadableTable("no column header with a year in a known format")


def _take_unit(top: list[list[str]]) -> Unit:
    """Find currency and scale, and remove them from the cells."""
    found = set()
    for row in top:
        for column, cell in enumerate(row):
            found |= {Unit(currency, SCALES[scale]) for currency, scale in _UNIT.findall(cell)}
            row[column] = _UNIT.sub("", cell).strip()
    if len(found) != 1:
        raise UnreadableTable(f"expected one unit such as 'HUF million', found {len(found)}")
    return found.pop()


def _take_notes_header(top: list[list[str]]) -> int | None:
    """Find the column of note numbers by its header, and remove the header."""
    found = None
    for row in top:
        for column, cell in enumerate(row):
            if column > 0 and _NOTES_HEADER.fullmatch(cell):
                found = column
                row[column] = ""
            elif column == found and _NOTES_PART.fullmatch(cell):
                row[column] = ""
    return found


def _join_labels(
    lines: list[_Line], problems: list[str]
) -> tuple[list[tuple[str, _Line]], list[str]]:
    """Put wrapped labels together, and tell them from headings.

    Two layouts occur. MOL prints the figures beside the last line of the label, and that line then
    begins with a small letter. MVM prints them between the two lines of the label.
    """
    result: list[tuple[str, _Line]] = []
    headings: list[str] = []
    waiting: list[str] = []  # lines without figures since the last row
    rest = iter(enumerate(lines))
    for index, line in rest:
        label = line.label
        if not line.has_figures:
            if waiting and label[0].islower():
                waiting[-1] += f" {label}"
            else:
                waiting.append(label)
            continue
        joined = False
        if not label:
            below = lines[index + 1] if index + 1 < len(lines) else None
            if waiting and below and not below.has_figures:
                label, joined = f"{waiting.pop()} {below.label}", True
                next(rest)
            else:
                problems.append(f"figures without a label: {' | '.join(line.cells)}")
        elif label[0].islower():
            if waiting:
                label, joined = f"{waiting.pop()} {label}", True
            else:
                problems.append(f"{label}: the beginning of the label is missing")
        if joined:
            heading, label = _split_heading(label)
            waiting += [heading] if heading else []
        headings += waiting
        waiting = []
        result.append((label, line))
    headings += waiting
    problems += [f"{h}: unclear where this line belongs" for h in headings if h[0].islower()]
    return result, headings


def _split_heading(label: str) -> tuple[str, str]:
    """Separate 'Heading: label' after joining. A colon inside parentheses does not count."""
    depth = 0
    for index, character in enumerate(label):
        depth += (character == "(") - (character == ")")
        if depth == 0 and label[index : index + 2] == ": ":
            return label[: index + 1], label[index + 2 :]
    return "", label


def _read_row(
    label: str, line: _Line, columns: dict[int, int], unit: Unit, problems: list[str]
) -> Row:
    name = label.rstrip("*")
    if f"({unit.currency})" in name:  # earnings per share are not in millions
        unit = Unit(unit.currency, 1)
    figures = []
    for (column, year), cell in zip(columns.items(), line.cells, strict=True):
        if not cell:
            problems.append(f"{name}: no figure for {year}, although the row has others")
            continue
        try:
            number, marks = parse_number(cell)
        except UnreadableNumber:
            problems.append(f"{name}: cannot read {cell!r} for {year}")
            continue
        position = (line.row, column)
        figures.append(Figure(year, number * unit.scale, cell, unit, marks, position))
    return Row(name, label[len(name) :], tuple(figures))
