"""The sheets of the downloaded file as tables for the page, written by the same code."""

from collections.abc import Callable, Mapping
from typing import Any, NamedTuple

from analyst.types import Answer
from analyst.workbook import write_sheets

_LOOK: dict[str, Callable[[float], str]] = {  # the number formats of the file
    "#,##0": "{:,.0f}".format,
    "#,##0.00": "{:,.2f}".format,
    "0.0%": "{:.1%}".format,
    "0.00": "{:.2f}".format,
    "0.0": "{:.1f}".format,
}


class Table(NamedTuple):
    columns: list[str]
    rows: list[list[str]]
    numbers: set[str]  # columns that stand on the right


def preview(answer: Answer) -> dict[str, Table]:
    """Each sheet with figures or quotes. The question and the answer are on the page already."""
    book = _Book()
    write_sheets(book, answer)
    return {name: sheet.table() for name, sheet in book.sheets.items()}


class _Book:
    """Takes what is written into the file, and keeps the text of every cell."""

    def __init__(self) -> None:
        self.sheets: dict[str, _Sheet] = {}

    def add_format(self, look: Mapping[str, Any]) -> Mapping[str, Any]:
        return look

    def add_worksheet(self, name: str) -> "_Sheet":
        self.sheets[name] = _Sheet()
        return self.sheets[name]


class _Sheet:
    def __init__(self) -> None:
        self._cells: dict[tuple[int, int], str] = {}
        self._numbers: set[int] = set()

    def set_column(self, *_: object) -> None:
        """The page finds the widths by itself."""

    def freeze_panes(self, *_: object) -> None:
        """The page has no panes."""

    def write_string(self, row: int, column: int, text: str, _: object = None) -> None:
        self._cells[row, column] = " ".join(text.split())

    def write_number(
        self, row: int, column: int, number: float, look: Mapping[str, Any] | None = None
    ) -> None:
        show = _LOOK.get((look or {}).get("num_format", ""), str)
        self._cells[row, column] = show(number)
        self._numbers.add(column)

    def write_formula(
        self, row: int, column: int, _: str, look: Mapping[str, Any], value: float
    ) -> None:
        self.write_number(row, column, value, look)

    def write_url(self, row: int, column: int, link: str, **_: object) -> None:
        self._cells[row, column] = link

    def table(self) -> Table:
        height, width = (max(place) + 1 for place in zip(*self._cells, strict=True))
        rows = [[self._cells.get((row, n), "") for n in range(width)] for row in range(height)]
        return Table(rows[0], rows[1:], {rows[0][n] for n in self._numbers})
