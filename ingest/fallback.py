"""Read a table a second time, from the positions of the words on the page.

Docling looks at the picture of a table and can merge or shift rows. This parser knows nothing
about tables. It puts words of the same height into one line and assigns each to the column whose
header ends at the same place, because figures are aligned on the right. The cells then go through
the same normaliser and the same checks, and the version with more correct sums is kept.
"""

from collections import Counter
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, NamedTuple, Protocol

from ingest.check import READINGS, Check, Company, check_report, plain
from ingest.normalise import NOTES_HEADER, UNIT, UnreadableTable, parse_year
from ingest.parse import Box, Cell, PageTable, ParsedFact, Statement, read_statement

PARSER = "pdfplumber"
SAME_LINE = 2.5  # points between the middles of two words on one line; lines are 10 or more apart
GAP = 5.0  # points between two cells; words of one cell are at most 3 apart
MARGIN = 15.0  # points around Docling's table, in case it missed the first or last line


class Word(NamedTuple):
    text: str
    left: float
    top: float
    right: float
    bottom: float

    @property
    def box(self) -> Box:
        return self.left, self.top, self.right, self.bottom


@dataclass(frozen=True)
class Choice:
    """Which version of a statement was kept, with the number of sums that are right in each."""

    report: str
    statement: str
    first: int
    second: int | None  # None if the second parser could not read the table
    kept: str


class Placed(Protocol):
    @property
    def top(self) -> float: ...
    @property
    def bottom(self) -> float: ...


def group_lines[W: Placed](words: Iterable[W]) -> list[list[W]]:
    """Put words at the same height together, from the top of the page to the bottom."""
    lines: list[list[W]] = []
    for word in sorted(words, key=lambda word: word.top + word.bottom):
        middle = (word.top + word.bottom) / 2
        if lines and middle - (lines[-1][0].top + lines[-1][0].bottom) / 2 < SAME_LINE:
            lines[-1].append(word)
        else:
            lines.append([word])
    return lines


def _cells(line: Iterable[Word]) -> list[Word]:
    """Join words that stand close together."""
    cells: list[Word] = []
    for word in sorted(line, key=lambda word: word.left):
        if cells and word.left - cells[-1].right < GAP:
            cells[-1] = _join(cells[-1], word)
        else:
            cells.append(word)
    return cells


def _join(one: Word, other: Word) -> Word:
    return Word(
        f"{one.text} {other.text}",
        min(one.left, other.left),
        min(one.top, other.top),
        max(one.right, other.right),
        max(one.bottom, other.bottom),
    )


def table_from_words(page: int, words: Iterable[Word], region: Box) -> PageTable:
    """Build the table from all words inside the region."""
    left, top, right, bottom = region
    inside = [
        word
        for word in words
        if left <= (word.left + word.right) / 2 <= right
        and top <= (word.top + word.bottom) / 2 <= bottom
    ]
    lines = [_cells(line) for line in group_lines(inside)]
    headers = _headers(page, lines)
    grid = []
    for line in lines:
        row: list[Word | None] = [None] * (len(headers) + 1)
        for cell in line:
            column = 0
            if (cell.left + cell.right) / 2 >= headers[0].left:
                distances = [abs(cell.right - header.right) for header in headers]
                column = 1 + distances.index(min(distances))
            present = row[column]
            row[column] = _join(present, cell) if present else cell
        grid.append(tuple(Cell(c.text, c.box) if c else Cell("", None) for c in row))
    return PageTable(page, tuple(grid))


def _headers(page: int, lines: list[list[Word]]) -> list[Word]:
    """Find the cells above the columns: the years, and "Notes" in a line close to them."""
    for index, line in enumerate(lines):
        years = [cell for cell in line if parse_year(UNIT.sub("", cell.text)) is not None]
        if years:
            near = [cell for other in lines[max(0, index - 1) : index + 2] for cell in other]
            notes = [cell for cell in near if NOTES_HEADER.fullmatch(cell.text)]
            return sorted([*years, *notes], key=lambda cell: cell.right)
    raise UnreadableTable(f"page {page}: no year above a column")


def read_again(first: Statement, words: Callable[[int], Iterable[Word]]) -> Statement:
    """Read a statement in the places where Docling found its tables."""
    tables = []
    for page, (left, top, right, bottom) in first.regions:
        region = (left - MARGIN, top - MARGIN, right + MARGIN, bottom + MARGIN)
        tables.append(table_from_words(page, words(page), region))
    return read_statement(first.report, first.name, tables, first.printed_offset, PARSER)


class Pdfplumber:
    """The words of a page. Keeps the file open, because a report has several statements."""

    def __init__(self, pdf: Path) -> None:
        # Imported here, so that the rest works where it is not installed, as in CI.
        import pdfplumber

        self._pdf: Any = pdfplumber.open(pdf)

    def words(self, page: int) -> list[Word]:
        return [
            Word(word["text"], *(round(word[side], 1) for side in ("x0", "top", "x1", "bottom")))
            for word in self._pdf.pages[page - 1].extract_words()
        ]


def choose(
    company: Company, statements: Sequence[Statement], second: Mapping[str, Statement]
) -> tuple[list[Statement], list[Choice]]:
    """Replace a statement that has a problem, if its second version is better.

    `second` holds the statements that the second parser could read. All sums of the report are
    counted, because some of them compare two statements. If that number is equal, the version
    with fewer problems and labels in doubt is better. If that is equal too, the first one stays.
    """
    current = list(statements)
    choices = []
    for index, statement in enumerate(statements):
        checks = check_report(company, current)
        wrong = any(c.statement == statement.name and not c.passed for c in checks)
        if not (wrong or statement.problems):
            continue
        right = sum(check.passed is True for check in checks)
        right_again = None
        kept = statement
        if other := second.get(statement.name):
            changed = [*current[:index], other, *current[index + 1 :]]
            right_again = sum(check.passed is True for check in check_report(company, changed))
            if (right_again, -_doubts(other)) > (right, -_doubts(statement)):
                current, kept = changed, other
        parser = kept.facts[0].parser if kept.facts else ""
        choices.append(Choice(statement.report, statement.name, right, right_again, parser))
    return current, choices


def _doubts(statement: Statement) -> int:
    return len(statement.problems) + len(statement.doubtful)


def _lines(statement: Statement) -> dict[tuple[str, int, int], ParsedFact]:
    """The figures by label, occurrence and year."""
    seen: Counter[tuple[str, int]] = Counter()
    result = {}
    for fact in statement.facts:
        name = plain(fact.label)
        seen[name, fact.year] += 1
        result[name, seen[name, fact.year], fact.year] = fact
    return result


def unconfirmed(
    checks: Iterable[Check],
    statements: Iterable[Statement],
    first: Iterable[Statement],
    second: Mapping[str, Statement],
) -> list[Check]:
    """Fail the figures that differ between two statements, unless both parsers read them alike.

    The company may have printed two values. But two figures in the wrong order look the same, and
    the sums of their own statement still fit.
    """
    differing = {
        fact_id
        for check in checks
        if check.passed is False and check.between_statements
        for fact_id in check.fact_ids
    }
    readings = {statement.name: _lines(statement) for statement in first}
    result = []
    for statement in statements:
        one = readings[statement.name]
        other = _lines(second[statement.name]) if statement.name in second else {}
        in_doubt = tuple(
            fact.id
            for key, fact in _lines(statement).items()
            if fact.id in differing
            and not (key in one and key in other and one[key].value == other[key].value)
        )
        if in_doubt:
            result.append(
                Check(statement.report, statement.name, None, READINGS, in_doubt, None, None, False)
            )
    return result


def disagreements(first: Statement, second: Statement) -> list[str]:
    """List the lines where two readings of a table differ.

    Sums cannot notice two labels that were swapped. Two parsers that work in different ways can.
    """
    one, other = _lines(first), _lines(second)
    result = []
    for key in dict.fromkeys([*one, *other]):
        values = [side[key].printed if key in side else "nothing" for side in (one, other)]
        if key not in one or key not in other or one[key].value != other[key].value:
            fact = one.get(key) or other[key]
            result.append(f"{fact.label or '(no label)'}, {fact.year}: {' or '.join(values)}")
    return result
