"""The columns of a row, which the text of a PDF does not have."""

from decimal import Decimal

import pytest

from analyst.amounts import amounts, year_of
from analyst.tables import Column, cells, number, read


@pytest.mark.req("GR-4", "WW-3")
@pytest.mark.parametrize(
    ("line", "label", "values"),
    [
        ("Cash 271,030 297,501 -26,471 -9", "Cash", ("271,030", "297,501", "-26,471", "-9")),
        ("Loss (33.4) 11.7 n.a.", "Loss", ("(33.4)", "11.7", "n.a.")),
        ("Note 5 on loans", "Note 5 on loans", ()),
    ],
)
def test_numbers_at_the_end_are_the_cells(line: str, label: str, values: tuple[str, ...]) -> None:
    assert cells(line) == (label, values)


@pytest.mark.req("GR-4", "WW-3")
@pytest.mark.parametrize(
    ("cell", "value"),
    [("(33.4)", "-33.4"), ("-26,471", "-26471"), ("+8", "8"), ("15%", "15"), ("271,030", "271030")],
)
def test_brackets_mean_minus(cell: str, value: str) -> None:
    assert number(cell) == Decimal(value)


@pytest.mark.req("GR-4", "WW-3")
@pytest.mark.parametrize("cell", ["-", "n.a.", "31.12.2025", "0.5/0.6"])
def test_what_is_no_number_has_no_value(cell: str) -> None:
    assert number(cell) is None


NOW, BEFORE = Column("value", 2025), Column("value", 2024)
CHANGE, PERCENT = Column("change", 2025), Column("percent", 2025)


@pytest.mark.req("GR-4", "WW-3")
@pytest.mark.parametrize(
    ("header", "line", "columns"),
    [
        ("HUF million 2025 2024", "Cash 5 4", (NOW, BEFORE)),
        ("HUF million 2024 2025", "Cash 4 5", (BEFORE, NOW)),
        ("31.12.2025 31.12.2024 Change Change %", "Cash 5 4 1 25", (NOW, BEFORE, CHANGE, PERCENT)),
        ("Indicators", "Cash 500 400 100 25", (NOW, BEFORE, CHANGE, PERCENT)),
        ("Indicators", "Cash 500 400 25", (NOW, BEFORE, PERCENT)),
        ("Land Buildings Other Total", "Cash 5 4 3 9", ()),
        ("2025 2024 2025 2024", "Cash 5 4 3 2", ()),
    ],
)
def test_columns_are_known_or_nothing_is_said(
    header: str, line: str, columns: tuple[Column, ...]
) -> None:
    found = read(f"{header}\n{line}", line, 2025)
    assert found is not None
    assert found.columns == columns


@pytest.mark.req("GR-4", "WW-3")
@pytest.mark.parametrize(
    ("text", "years"),
    [
        ("5 in 2025, compared to 4 in 2024", [2025, 2024]),
        ("In 2024 it was 4, and in 2025 it was 5", [2024, 2025]),
        ("HUF 5 million (31 December 2024: HUF 4 million)", [None, 2024]),
        ("rose from 4 to 5 in 2025", [None, 2025]),
    ],
)
def test_each_number_has_its_own_year(text: str, years: list[int | None]) -> None:
    found = amounts(text)
    assert [year_of(text, one, found) for one in found] == years


@pytest.mark.req("GR-4", "WW-3")
def test_number_is_read_with_its_unit() -> None:
    found = amounts("On 31 December 2025, it lost HUF 1,049.7 billion, -9% or (12) USD mn.")
    assert [(str(a.number), a.currency, a.scale, a.percent, a.negative) for a in found] == [
        ("1049.7", "HUF", 9, False, False),
        ("9", "", None, True, True),
        ("12", "USD", 6, False, True),
    ]
