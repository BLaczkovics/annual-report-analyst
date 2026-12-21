"""Finds the words that the model quoted in their passage, and completes what it cut short."""

import re
from bisect import bisect_left
from itertools import pairwise
from operator import itemgetter

from analyst.types import Finding

# Typesetting, not words: quotation marks, dashes, and the dots of a quote that was cut short
_MARKS = str.maketrans(
    {"“": '"', "”": '"', "„": '"', "‘": "'", "’": "'", "–": "-", "—": "-", "…": ""}  # noqa: RUF001
)

_END = re.compile(r"[.!?]\s+(?=[A-Z\"])|\n(?=[•-]|o [A-Z])")  # of a sentence
_NOT = re.compile(r"\b(?:not|no|never|without|neither|nor|cannot)\b", re.IGNORECASE)
_CELL = r"(?:\(?[-+]?\d[\d.,/+-]*\)?%?|[-–]|n\.?/?a\.?)"  # noqa: RUF001
_CELLS = re.compile(rf"(?:^|\s){_CELL}\s+{_CELL}\s*$")  # a line that ends in two cells of a table
_LAST_NUMBER = re.compile(  # but not "a loan of HUF 385", which goes on in the next line
    r"(?<!\b(?:of|by|to|in|at))(?<!\b(?:HUF|EUR|USD|and|for|was))(?<!\b(?:from|than|were|with))"
    r"\s(?!20\d\d$)\(?[-+]?\d[\d.,]*\)?%?$"
)
_PRINTED = 60  # letters: a shorter line is a heading, or the last one of a paragraph
LONGEST = 600  # letters of a quote


def is_quoted(finding: Finding) -> bool:
    """Compare without spaces and hyphens, which the reading of a PDF puts into words.

    A row of a table may be quoted with its heading, so the lines may stand apart. Then each one
    has to be a row, a heading or a sentence, in the order of the passage.
    """
    text, quote = finding.passage.text, finding.quote
    if is_cut(finding):
        return False
    if _span(text, quote):
        return True
    lines = [line for line in quote.splitlines() if _letters(line).strip(".")]
    spans = [span for line in lines if (span := _span(text, line))]
    if not lines or len(spans) < len(lines) or spans != sorted(spans):
        return False
    return all(_is_whole(text, *span) for span in spans) and all(
        _belongs(text, one, other) for one, other in pairwise(spans)
    )


def _is_whole(text: str, start: int, end: int) -> bool:
    """A row, or a heading or sentence. A printed line of running text is only a piece of one."""
    first, last = text.rfind("\n", 0, start) + 1, (text + "\n").index("\n", end - 1)
    if _Lines(text).is_row(end - 1):
        return text[first:start].strip() == "" == text[end:last].strip()
    return _whole_span(text, start, end) == (start, end)


def _belongs(text: str, one: tuple[int, int], other: tuple[int, int]) -> bool:
    """No other heading stands between a heading and its row."""
    lines = _Lines(text)
    if lines.is_row(one[1] - 1):
        return True
    at = lines.end(one[1] - 1) + 1
    while at < other[0]:
        if not lines.is_row(at) and not re.search(r"20\d\d|HUF|EUR|USD", text[at : lines.end(at)]):
            return False
        at = lines.end(at) + 1
    return True


def printed_lines(finding: Finding) -> list[str]:
    """The quote with the line breaks of its passage, which the model often leaves out."""
    span = _span(finding.passage.text, finding.quote)
    return (finding.passage.text[slice(*span)] if span else finding.quote).splitlines()


def whole_sentence(text: str, quote: str) -> str:
    """The sentence that is quoted, in the letters of the passage. A "not" can be missing."""
    span = _span(text, quote)
    if span is None:
        return quote
    whole = " ".join(text[slice(*_whole_span(text, *span))].split())
    part = " ".join(text[slice(*span)].split())
    leaves_out_a_not = len(_NOT.findall(whole)) > len(_NOT.findall(part))
    return whole if len(whole) <= LONGEST or leaves_out_a_not else part


def first_line(finding: Finding) -> int:
    """The printed line of the passage where the quote begins."""
    span = _span(finding.passage.text, finding.quote)
    return finding.passage.text.count("\n", 0, span[0]) if span else 0


def _whole_span(text: str, start: int, end: int) -> tuple[int, int]:
    lines = _Lines(text)
    if lines.is_row(end - 1):  # the next row says something else
        end = lines.end(end - 1)
    elif text[end - 1] not in ".!?":
        rest = _END.search(text, end)
        end = lines.before_a_row(end, rest.start() + 1 if rest else len(text))
    return lines.beginning(start), end


class _Lines:
    """The printed lines of a passage: rows of tables, headings, and running text."""

    def __init__(self, text: str) -> None:
        self._text = text

    def end(self, at: int) -> int:
        end = self._text.find("\n", at)
        return end if end >= 0 else len(self._text)

    def is_row(self, at: int) -> bool:
        """A line with one number is a row if the line above or below ends in a number as well."""
        first, end = self._start(at), self.end(at)
        line = self._text[first:end].rstrip()
        if _CELLS.search(line):
            return True
        above = self._text[self._start(first - 1) : first - 1] if first else ""
        below = self._text[end + 1 : self.end(end + 1)]
        near = any(_LAST_NUMBER.search(other.rstrip()) for other in (above, below))
        return near and bool(_LAST_NUMBER.search(line))

    def before_a_row(self, at: int, end: int) -> int:
        """The table below a heading is not a part of it."""
        line = self.end(at)
        while line < end:
            if self.is_row(line + 1):
                return line
            line = self.end(line + 1)
        return end

    def beginning(self, at: int) -> int:
        """Where the sentence begins that is quoted from here, or the row of a table."""
        first = self._start(at)
        ends = [found.end() for found in _END.finditer(self._text, 0, at + 1) if found.end() <= at]
        begun = ends[-1] if ends else 0
        if self.is_row(at):  # no numbers are added
            return at if re.search(r"\d", self._text[first:at]) else max(first, begun)
        while first > begun:  # a sentence can run over lines, but not over a heading or a row
            above = self._start(first - 1)
            short = first - above < _PRINTED and not self._text[first].islower()
            if short or self.is_row(above):
                return first
            first = above
        return begun

    def _start(self, at: int) -> int:
        return self._text.rfind("\n", 0, at) + 1


def _span(text: str, quote: str) -> tuple[int, int] | None:
    """Where the quote stands, unless it begins or ends inside a number or a word."""
    letters, places = _with_places(text)
    wanted = _letters(quote).strip(".")
    at = letters.find(wanted) if wanted else -1
    while at >= 0:
        start, end = places[at], places[at + len(wanted) - 1] + 1
        before = text[max(0, start - 3) : start]
        cut = (
            re.search(r"\d[.,]?\Z", before)
            if text[start].isdigit()
            else re.search(r"[^\W\d_]-\Z", before)  # "Non-" of "Non-current"
            or (re.search(r"[^\W\d_]-\n\Z", before) and text[start].islower())
            or (re.search(r"[^\W\d_]\Z", before) and text[start].islower())
        )
        if not cut and not (text[end - 1].isdigit() and re.match(r"[.,]?\d", text[end:])):
            return start, end + (text[end : end + 1] == ".")
        at = letters.find(wanted, at + 1)
    return None


def is_cut(finding: Finding) -> bool:
    """A passage can begin in the middle of a sentence. What is missing may turn its meaning."""
    text = finding.passage.text.strip()
    if re.match(r"[a-z]\)", text):  # a heading
        return False
    return text[:1].islower() and _letters(text).startswith(_letters(finding.quote)[:20])


def same_words(one: str, other: str) -> bool:
    """Say whether one quote holds the other."""
    a, b = _letters(one), _letters(other)
    return bool(a and b) and (a in b or b in a)


def _letters(text: str) -> str:
    return _with_places(text)[0]


def _with_places(text: str) -> tuple[str, list[int]]:
    """The text without spaces and hyphens, and where each letter of it stands."""
    marks = [(letter, at) for at, sign in enumerate(text) for letter in _without_marks(sign)]
    for gap in reversed(list(re.finditer(r"(?<=\d)\s+(?=\d)", text))):  # "9 717" is not "97 17"
        marks.insert(bisect_left(marks, gap.start(), key=itemgetter(1)), (" ", gap.start()))
    kept = [
        (letter, at)
        for n, (letter, at) in enumerate(marks)
        if letter != "-"  # at the end of a printed line, a hyphen is not part of the word
        or not (0 < n < len(marks) - 1 and (marks[n - 1][0] + marks[n + 1][0]).isalpha())
    ]
    return "".join(letter for letter, _ in kept), [at for _, at in kept]


def _without_marks(sign: str) -> str:
    return "" if sign.isspace() else sign.translate(_MARKS).casefold()
