"""Commentary and notes become passages that know their page and heading."""

import json
from itertools import pairwise
from pathlib import Path

import pytest

from ingest.chunk import LONGEST, Kind, Passage, TextWord, page_lines, passages, repeated_lines

pytestmark = pytest.mark.req("ING-8")

SAVED = Path(__file__).parent / "text"


def line(
    text: str, top: float, *, bold: bool = False, size: float = 9, left: float = 50
) -> list[TextWord]:
    words = []
    for word in text.split():
        right = left + 4.0 * len(word)
        words.append(TextWord(word, left, top, right, top + size, size, bold))
        left = right + 2
    return words


def saved(name: str) -> list[TextWord]:
    rows = json.loads((SAVED / f"{name}.json").read_text(encoding="utf-8"))["words"]
    return [TextWord(*row) for row in rows]


def split(*pages: list[TextWord], kind: Kind = "notes") -> list[Passage]:
    return passages("x", kind, dict(enumerate(pages, start=1)), printed_offset=0)


# Lines


def test_footnote_marks_and_chart_labels_are_left_out() -> None:
    words = [*line("Consumer Services 235.2", 10), *line("(9)", 10, size=5, left=160)]
    words += line("80", 30) + line("J F M", 50, size=4)
    assert [found.text for found in page_lines(words)] == ["Consumer Services 235.2"]


def test_figures_between_two_lines_of_their_label_become_one_row() -> None:
    words = [
        *line("Cash flows before changes", 10),
        *line("753,683 1,042,923", 15.5, left=300),
        *line("in working capital", 21),
        *line("Changes in inventories 95,572 280,214", 36),
    ]
    assert [found.text for found in page_lines(words)] == [
        "Cash flows before changes in working capital 753,683 1,042,923",
        "Changes in inventories 95,572 280,214",
    ]


def test_bold_or_larger_lines_are_headings_but_totals_are_not() -> None:
    words = [
        *line("5. Finance result", 10, size=11, bold=True),
        *line("Interest expense 25,647 21,636", 30),
        *line("Total finance expense 104,849 155,716", 45, bold=True),
        *line("The interest is paid every year on all the loans.", 60),
    ]
    assert [found.heading for found in page_lines(words)] == [True, False, False, False]


def test_date_is_not_a_chapter_number() -> None:
    words = [
        *line("2.4. Retail", 10, bold=True),
        *line("31.12.2025 non- 31.12.2024 non-", 25, bold=True),
        *line("Loans 274,118 288,375", 40),
    ]
    assert [found.heading for found in page_lines(words)] == [True, False, False]


def test_titles_of_columns_are_no_heading() -> None:
    words = [*line("3.3 UPSTREAM", 10, bold=True), *line("Total - FY Total - FY", 25, bold=True)]
    assert [found.heading for found in page_lines(words)] == [True, False]


# Passages


def test_passage_knows_where_it_comes_from() -> None:
    words = [*line("Retail", 10, bold=True), *line("EBITDA is up on the period before.", 25)]
    (passage,) = passages("mvm-2025", "commentary", {234: words}, printed_offset=209)
    assert (passage.report, passage.kind) == ("mvm-2025", "commentary")
    assert (passage.page_pdf, passage.page_printed) == (234, 25)
    assert passage.section == "Retail"
    assert passage.text == "Retail\nEBITDA is up on the period before."
    assert passage.id == "mvm-2025/commentary/234/0"


def test_no_passage_crosses_a_page() -> None:
    found = split(line("The end of one page", 10), line("and the start of the next one.", 10))
    assert [(p.page_pdf, p.text) for p in found] == [
        (1, "The end of one page"),
        (2, "and the start of the next one."),
    ]


def test_heading_is_carried_to_the_next_page() -> None:
    first = [*line("Loan collateral", 10, bold=True), *line("The loans are secured.", 25)]
    _, second = split(first, line("The loans of the parent company are not secured.", 10))
    assert second.section == "Loan collateral"


def test_long_text_is_cut_between_lines_with_one_line_repeated() -> None:
    sentences = [f"Sentence number {n} says something about the year." for n in range(80)]
    words = [word for n, text in enumerate(sentences) for word in line(text, 10 * (n + 1))]
    found = split(words)
    assert len(found) > 1
    assert all(len(passage.text) <= LONGEST for passage in found)
    for one, other in pairwise(found):
        assert other.text.splitlines()[0] == one.text.splitlines()[-1]
    assert {text for p in found for text in p.text.splitlines()} == set(sentences)


def test_a_table_that_is_cut_repeats_its_years() -> None:
    """Without them, nobody can tell which figure belongs to which year."""
    words = [*line("Borrowings", 10, bold=True), *line("HUF million 31.12.2025 31.12.2024", 20)]
    for n in range(80):
        words += line(f"Loan number {n} 274,118 288,375", 30 + 10 * n)
    found = split(words)
    assert len(found) > 1
    assert all("31.12.2025 31.12.2024" in passage.text for passage in found)


def test_lines_on_every_page_are_left_out() -> None:
    pages = {
        n: [*line(f"Annual Report of the Group {n}", 5), *line(f"Text number {'x' * n} here", 30)]
        for n in range(1, 9)
    }
    assert repeated_lines(pages) == {"annual report of the group #"}
    found = passages("x", "notes", pages, printed_offset=0)
    assert not any("Annual Report" in passage.text for passage in found)


# Real pages


def test_segment_figures_of_a_real_page_are_kept() -> None:
    found = passages("mvm-2025", "commentary", {234: saved("mvm-2025-234")}, printed_offset=209)
    (passage,) = (p for p in found if "EBITDA 146,301" in p.text)
    assert "EBITDA 146,301 37,284 +109,017 +292" in passage.text.splitlines()
    assert "FY 2025 FY 2024" in passage.text
    assert "Retail and customer relations" in passage.section


def test_note_number_stands_above_its_text_on_a_real_page() -> None:
    found = split(saved("mol-2025-216"))
    (passage,) = (p for p in found if "Total finance expense 104,849 155,716" in p.text)
    assert "5. Finance result" in passage.section
