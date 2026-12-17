"""Cut commentary and notes into passages that can be searched and cited.

    python -m ingest.chunk            number and size of the passages of each report

The text comes from the text layer of the PDF. Tables stay in it, one row on one line, because
some figures stand nowhere else, such as the EBITDA of MVM's segments. These figures are not
checked by any sum. A passage never crosses a page, so it always has exactly one page number.
"""

import re
import sys
from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from itertools import groupby
from pathlib import Path
from typing import Any, Literal, NamedTuple

import duckdb

from ingest.fallback import group_lines
from ingest.manifest import Report, load
from ingest.normalise import UNIT

Kind = Literal["commentary", "notes"]

LONGEST = 1400  # characters, about 350 tokens of English text
SHORTEST = 500  # a small heading starts a new passage only after this many characters
SMALLEST = 6.5  # points; marks of footnotes and labels of charts are smaller, text is 7 or more
LARGER = 1.5  # points above the size of the text make a line a heading, also if it is not bold

_LETTER = re.compile(r"[^\W\d_]")
_NUMBERED = re.compile(r"(?:\d{1,2}\.)+(?:\d{1,2})? ")  # "5. Finance result", "2.4. Retail"
_FIGURE = re.compile(r"\d{1,3}(?:,\d{3})+|\(\d|\d\.\d|[-+]\d| \d+$")
_YEAR = re.compile(r"\b20\d\d\b")
_COLUMNS = re.compile(r"\bFY\b")  # "FY 2025", in the titles of columns
_LONE_NUMBER = re.compile(r"-?\d{1,3}%?")  # page numbers, scales of charts


class TextWord(NamedTuple):
    text: str
    left: float
    top: float
    right: float
    bottom: float
    size: float
    bold: bool


@dataclass(frozen=True)
class Line:
    text: str
    heading: bool


@dataclass(frozen=True)
class Passage:
    report: str
    kind: Kind
    number: int  # on this page, from 0
    section: str  # the headings above it
    text: str
    page_pdf: int
    page_printed: int

    @property
    def id(self) -> str:
        return f"{self.report}/{self.kind}/{self.page_pdf}/{self.number}"

    @property
    def searched(self) -> str:
        """What is compared with the question: the text with the headings above it."""
        return self.text if self.text.startswith(self.section) else f"{self.section}\n{self.text}"


def page_lines(words: Iterable[TextWord]) -> list[Line]:
    """Put the words of a page into lines, as a person would read them."""
    words = [word for word in words if word.size >= SMALLEST]
    if not words:
        return []
    sizes: Counter[float] = Counter()
    for word in words:
        sizes[word.size] += len(word.text)
    usual = sizes.most_common(1)[0][0]

    rows = [sorted(row, key=lambda word: word.left) for row in group_lines(words)]
    result = []
    for row in _join_rows(rows):
        text = " ".join(word.text for word in row)
        if not _LONE_NUMBER.fullmatch(text):
            result.append(Line(text, _is_heading(text, row, usual)))
    return result


def _join_rows(rows: list[list[TextWord]]) -> list[list[TextWord]]:
    """MVM prints figures at half height between the two lines of their label. Join the three."""
    result: list[list[TextWord]] = []
    index = 0
    while index < len(rows):
        three = rows[index : index + 3]
        if len(three) == 3 and _is_split_row(*three):
            above, figures, below = three
            result.append([*above, *below, *figures])
            index += 3
        else:
            result.append(three[0])
            index += 1
    return result


def _is_split_row(above: list[TextWord], figures: list[TextWord], below: list[TextWord]) -> bool:
    def letters(row: list[TextWord]) -> bool:
        return any(_LETTER.search(word.text) for word in row)

    touching = (
        max(word.bottom for word in above) > min(word.top for word in figures)
        and max(word.bottom for word in figures) > min(word.top for word in below)
    )  # fmt: skip
    return touching and letters(above) and letters(below) and not letters(figures)


def _is_heading(text: str, row: list[TextWord], usual: float) -> bool:
    stands_out = all(word.bold for word in row) or min(w.size for w in row) > usual + LARGER
    title = _NUMBERED.sub("", text)
    table = _FIGURE.search(title) or len(_YEAR.findall(title)) > 1 or UNIT.search(title)
    table = table or _COLUMNS.search(title)
    return bool(stands_out and _LETTER.search(title) and not table and len(text) <= 120)


def _pattern(text: str) -> str:
    return re.sub(r"\d+", "#", text).casefold()


def repeated_lines(pages: Mapping[int, Iterable[TextWord]]) -> set[str]:
    """Find headers and footers: lines at the top or bottom of at least half of the pages."""
    seen: Counter[str] = Counter()
    for words in pages.values():
        lines = [line.text for line in page_lines(words)]
        seen.update({_pattern(text) for text in [*lines[:5], *lines[-2:]] if _LETTER.search(text)})
    return {pattern for pattern, times in seen.items() if times >= max(3, len(pages) / 2)}


def passages(
    report: str, kind: Kind, pages: Mapping[int, Iterable[TextWord]], printed_offset: int
) -> list[Passage]:
    """Cut the pages at headings, and where a passage would become too long."""
    repeated = repeated_lines(pages)
    headings = ("", "")
    result = []
    for page, words in sorted(pages.items()):
        lines = [line for line in page_lines(words) if _pattern(line.text) not in repeated]
        found, headings = _cut(lines, headings)
        for number, (section, text) in enumerate(found):
            place = (page, page - printed_offset)
            result.append(Passage(report, kind, number, section, "\n".join(text), *place))
    return result


def _cut(
    lines: Iterable[Line], headings: tuple[str, str]
) -> tuple[list[tuple[str, list[str]]], tuple[str, str]]:
    """Cut one page. `headings` are the last numbered heading and the last one below it."""
    found: list[tuple[str, list[str]]] = []
    current: list[str] = []
    years = ""  # the line above the current table that names its years
    for line in lines:
        length = sum(len(text) + 1 for text in current)
        begin = not current
        if line.heading:
            numbered = _NUMBERED.match(line.text)
            begin = begin or bool(numbered) or length >= SHORTEST
            headings = (line.text, "") if numbered else (headings[0], line.text)
            years = ""
            repeat = []
        else:
            repeat = current[-1:]
            if len(_YEAR.findall(line.text)) > 1:
                years = line.text
            elif years and current and _FIGURE.search(current[-1]) and current[-1] != years:
                repeat = [years, *repeat]
            begin = begin or length + len(line.text) > LONGEST
        if begin:
            current = [*repeat]
            found.append((" > ".join(part for part in headings if part), current))
        current.append(line.text)
    return [part for part in found if any(_LETTER.search(text) for text in part[1])], headings


def write_passages(
    db: duckdb.DuckDBPyConnection, found: Iterable[Passage], vectors: Iterable[list[float]]
) -> None:
    rows = [
        [p.id, p.report, p.kind, p.section, p.text, p.page_pdf, p.page_printed, vector]
        for p, vector in zip(found, vectors, strict=True)
    ]
    db.executemany("INSERT INTO chunks VALUES (?, ?, ?, ?, ?, ?, ?, ?)", rows)


def read_words(pdf: Path, pages: Iterable[int]) -> dict[int, list[TextWord]]:
    # Imported here, so that the rest works where it is not installed, as in CI.
    import pdfplumber

    sides = {"left": "x0", "top": "top", "right": "x1", "bottom": "bottom", "size": "size"}
    result = {}
    with pdfplumber.open(pdf) as file:
        for number in pages:
            page: Any = file.pages[number - 1]
            result[number] = [
                TextWord(
                    text=word["text"],
                    bold=any(name in word["fontname"] for name in ("Bold", "Black")),
                    **{name: round(word[key], 1) for name, key in sides.items()},
                )
                for word in page.extract_words(extra_attrs=["fontname", "size"])
            ]
            page.close()  # frees the memory of the page
    return result


def read_passages(report: Report, raw: Path) -> list[Passage]:
    """Cut commentary and notes of one report. A page without text is an error."""
    result = []
    parts: tuple[tuple[Kind, Any], ...] = (
        ("commentary", report.commentary),
        ("notes", report.notes),
    )
    for kind, places in parts:
        for place in places:
            first, last = place.pages
            pages = read_words(raw / report.pdf.file, range(first, last + 1))
            if empty := [number for number, words in pages.items() if not words]:
                raise ValueError(f"{report.id}: no text on page {empty[0]}")
            result += passages(report.id, kind, pages, place.printed_offset)
    return result


def main() -> int:
    raw = Path(sys.argv[1] if len(sys.argv) > 1 else "data/raw")
    print("| Report | Kind | Pages | Passages | Characters each |\n|---|---|---|---|---|")
    for report in load().reports:
        for kind, group in groupby(read_passages(report, raw), key=lambda passage: passage.kind):
            found = list(group)
            pages = len({passage.page_pdf for passage in found})
            average = sum(len(passage.text) for passage in found) // len(found)
            print(f"| {report.id} | {kind} | {pages} | {len(found)} | {average} |", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
