"""No figure is misread because of its format, and nothing is guessed."""

from decimal import Decimal
from pathlib import Path

import pytest

from ingest.normalise import (
    Table,
    Unit,
    UnreadableNumber,
    UnreadableTable,
    parse_number,
    parse_year,
    read_table,
)

pytestmark = pytest.mark.req("ING-3")

MILLION = 10**6


def grid(text: str) -> list[list[str]]:
    return [[cell.strip() for cell in line.split("|")] for line in text.strip().splitlines()]


def figures(table: Table) -> dict[str, list[str]]:
    return {row.label: [figure.printed for figure in row.figures] for row in table.rows}


@pytest.mark.parametrize(
    ("text", "value"),
    [
        ("9,178,677", "9178677"),
        ("(118,501)", "-118501"),
        ("-116,415", "-116415"),
        ("\N{MINUS SIGN}116,415", "-116415"),
        ("496.19", "496.19"),
        ("(0.61)", "-0.61"),
        ("7", "7"),
        ("-38", "-38"),
        ("0", "0"),
        ("-", "0"),
        ("\N{EN DASH}", "0"),
        (" 1,265 ", "1265"),
    ],
)
def test_known_formats(text: str, value: str) -> None:
    assert parse_number(text) == (Decimal(value), "")


@pytest.mark.parametrize(
    ("text", "value", "mark"),
    [("557,359,", "557359", ","), ("557,359.", "557359", "."), ("-31,301,", "-31301", ",")],
)
def test_stray_mark_is_removed_and_recorded(text: str, value: str, mark: str) -> None:
    assert parse_number(text) == (Decimal(value), mark)


@pytest.mark.parametrize(
    "text",
    [
        "3,806,355 5,975,709",  # two figures in one cell
        "HUF million 9,178,677",
        "9178677",  # not grouped: a comma may have been lost
        "2024",
        "28.",
        "15, 18",
        "12,",  # may be the beginning of 12,345
        "1,23",
        "1,2345",
        "1.234",  # a thousand or a fraction
        "0,123",
        "557,359,,",
        "(118,501",
        "118,501)",
        "(-118,501)",
        "118,501-",
        "1 234",
        "12.5%",
        "n/a",
        "",
    ],
)
def test_unknown_formats_are_not_guessed(text: str) -> None:
    with pytest.raises(UnreadableNumber):
        parse_number(text)


@pytest.mark.parametrize("text", ["2024", "31 Dec 2024", "31.12.2024"])
def test_year_of_a_column(text: str) -> None:
    assert parse_year(text) == 2024


@pytest.mark.parametrize("text", ["30.06.2024", "Q4 2024", "2024/2023", "Notes", "9,178", ""])
def test_other_headers_have_no_year(text: str) -> None:
    assert parse_year(text) is None


def test_unit_from_the_title_and_note_lists_dropped() -> None:
    table = read_table(
        grid("""
        Consolidated Statement of Cash Flows (in HUF million) | Note III. | 2024 | 2023
        Depreciation/ Amortisation | 1., 2., 3. | 268,045 | 265,926
        Dividends, interim dividends paid | 4.,14. | -141,068 | -417,058
        Liabilities held for sale | 11. | 15,086 | 0
        """)
    )
    assert table.problems == ()
    assert (table.years, table.unit) == ((2024, 2023), Unit("HUF", MILLION))
    assert [f.value for f in table.rows[1].figures] == [-141068 * MILLION, -417058 * MILLION]
    assert [f.year for f in table.rows[1].figures] == [2024, 2023]
    assert table.rows[2].figures[1].value == 0


def test_unit_and_notes_header_inside_the_first_row_of_figures() -> None:
    table = read_table(
        grid("""
         |  | 2024 | 2023
        Net sales | Notes | HUF million 9,178,677 | HUF million 8,908,499
        Total operating income | 3 | 9,248,514 | 8,966,036
        """)
    )
    assert table.problems == ()
    assert table.unit == Unit("HUF", MILLION)
    assert figures(table)["Net sales"] == ["9,178,677", "8,908,499"]


def test_unit_beside_a_heading() -> None:
    table = read_table(
        grid("""
         | Notes | 31 Dec 2024 | 31 Dec 2023
        NON-CURRENT ASSETS |  | HUF million | HUF million
        Investment property | 9 | 18,612 | 15,959
        EQUITY | 20 |  |
        Share capital |  | 79,443 | 79,192
        """)
    )
    assert table.problems == ()
    assert table.headings == ("NON-CURRENT ASSETS", "EQUITY")
    assert list(figures(table)) == ["Investment property", "Share capital"]


def test_earnings_per_share_are_not_in_millions() -> None:
    table = read_table(
        grid("""
         | Notes | 2024 | 2023
         |  | HUF million | HUF million
        Owners of parent |  | 327,265 | 529,918
        Basic earnings per share (HUF) discont.op. | 27 | (55.11) | (0.61)
        """)
    )
    owners, per_share = table.rows
    assert owners.figures[0].value == 327265 * MILLION
    assert per_share.figures[0].value == Decimal("-55.11")
    assert per_share.figures[0].unit == Unit("HUF", 1)


def test_label_wrapped_above_its_figures() -> None:
    """MOL: the figures stand beside the last line."""
    table = read_table(
        grid("""
         | Notes | 2024 | 2023
         |  | HUF million | HUF million
        Other comprehensive income |  |  |
        Other comprehensive income to be reclassified in subsequent |  |  |
        periods: |  |  |
        Exchange differences on translating foreign operations, |  |  |
        net of tax | 8 | 250,958 | (145,942)
        """)
    )
    assert table.problems == ()
    assert list(figures(table)) == [
        "Exchange differences on translating foreign operations, net of tax"
    ]
    assert table.headings == (
        "Other comprehensive income",
        "Other comprehensive income to be reclassified in subsequent periods:",
    )


def test_figures_between_the_lines_of_their_label() -> None:
    """MVM: the second line can begin with a capital letter, and a colon can be in the label."""
    table = read_table(
        grid("""
        Consolidated Statement of Comprehensive Income | Note | |
         |  | 2025 | 2024
        (in HUF million) | III. |  |
        Staff costs | 23. | 368,611 | 335,856
        Payment to Central Nuclear Financial Fund (hereinafter referred to as: |  |  |
         | 25. | 33,988 | 32,934
        CNFF) |  |  |
        Total comprehensive income attributable to the owners of the |  |  |
         |  | 191,312 | 556,473
        Company |  |  |
        """)
    )
    assert table.problems == ()
    assert table.headings == ()
    assert list(figures(table))[1:] == [
        "Payment to Central Nuclear Financial Fund (hereinafter referred to as: CNFF)",
        "Total comprehensive income attributable to the owners of the Company",
    ]


def test_footnote_star_is_removed_and_recorded() -> None:
    table = read_table(
        grid("""
        (in HUF million) | Note III. | 31.12.2025 | 31.12.2024
        Other non-financial assets* | 10. | 365,995 | 277,731
        *Comparative data has been adjusted due to a presentation change |  |  |
        """)
    )
    assert (table.rows[0].label, table.rows[0].marks) == ("Other non-financial assets", "*")
    assert table.problems == ()


HEADER = "(in HUF million) | Notes | 2024 | 2023\n"


@pytest.mark.parametrize(
    ("row", "problem"),
    [
        ("Total | | 3,806,355 5,975,709 | 1", "Total: cannot read '3,806,355 5,975,709' for 2024"),
        ("Loss | | | (449)", "Loss: no figure for 2024, although the row has others"),
        (" | | 355,810 | 567,455", "figures without a label: 355,810 | 567,455"),
        ("net of tax | 8 | 1 | 2", "net of tax: the beginning of the label is missing"),
        ("Goodwill | 97,087 | 98,662 | -", "Goodwill: '97,087' in note column"),
        ("Goodwill | | 1 | 2\nbelongs to | | |", "belongs to: unclear where this line belongs"),
    ],
)
def test_shifted_and_merged_cells_are_reported(row: str, problem: str) -> None:
    assert read_table(grid(HEADER + row)).problems == (problem,)


def test_column_without_a_year_is_reported() -> None:
    table = read_table(grid("(in HUF million) | 30.06.2025 | 2024\nGoodwill | 1 | 2"))
    assert table.problems == ("Goodwill: '1' in column 2, without a year",)
    assert table.years == (2024,)


@pytest.mark.parametrize(
    ("text", "reason"),
    [
        (" | 2024 | 2023\nNet sales | 1 | 2", "expected one unit"),
        (" | 2024 | 2023\nNet sales | HUF million 1 | EUR million 2", "found 2"),
        ("(in HUF m) | 2024 | 2023\nNet sales | 1 | 2", "expected one unit"),
        ("(in HUF million) | Q1 | Q2\nNet sales | 1 | 2", "no column header with a year"),
        ("(in HUF million) | 2024 | 2024\nNet sales | 1 | 2", "same year stands above two"),
    ],
)
def test_missing_or_unclear_header_is_an_error(text: str, reason: str) -> None:
    with pytest.raises(UnreadableTable, match=reason):
        read_table(grid(text))


def saved_tables() -> dict[str, str]:
    path = Path(__file__).parent / "tables" / "docling-trial.txt"
    parts = path.read_text(encoding="utf-8").split("== ")[1:]
    return dict(part.split("\n", 1) for part in parts)


# Everything Docling got wrong on these nine pages, and nothing else.
DOCLING_MISTAKES = {
    "mvm-2024 9": (
        "Liabilities Total equity and liabilities: cannot read '3,806,355 5,975,709' for 2024",
        "Liabilities Total equity and liabilities: cannot read '5,088,726 7,025,452' for 2023",
    ),
    "mol-2024 52": (
        "figures without a label: 355,810 | 567,455",
        "Profit/(Loss) for the year from discontinued operations:"
        " no figure for 2024, although the row has others",
        "Profit/(Loss) for the year: no figure for 2023, although the row has others",
    ),
}


@pytest.mark.parametrize("page", saved_tables())
def test_real_pages(page: str) -> None:
    table = read_table(grid(saved_tables()[page]))
    assert table.unit == Unit("HUF", MILLION)
    assert table.years == (2024, 2023)
    assert table.problems == DOCLING_MISTAKES.get(page, ())


def test_heading_is_separated_from_the_label_that_follows_it() -> None:
    """On this page Docling merged the end of a heading with the beginning of a label."""
    table = read_table(grid(saved_tables()["mol-2024 52"]))
    label = (
        "Changes in fair value of equity instruments at fair value through other"
        " comprehensive income, net of tax"
    )
    assert figures(table)[label] == ["12,028", "17,340"]
