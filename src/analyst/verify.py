"""Checks what the model wrote about passages before anyone sees it. No model is involved.

Sentences about figures of the statements need no check here: code writes them.
"""

import re

from analyst.types import Finding, Reading

_YEAR = re.compile(r"\b20\d\d\b")
_NUMBER = re.compile(r"\d(?:[\d.,]*\d)?")
_UNITS = {
    "HUF": r"HUF|forint",
    "EUR": r"\bEUR\b|€|\beuros?\b",
    "USD": r"USD|\$|dollar",
    "thousand": r"thousand|'000|\bth\b",
    "million": r"million|(?<![a-z])mn?\b",  # also "HUF 402.1mn"
    "billion": r"billion|(?<![a-z])bn\b",
}
_DAY = re.compile(r"\b\d{1,2}(?=\s+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec))")
# With these words, the model explained a quote instead of repeating it.
_MEANING = re.compile(
    r"\b(?:indicat|suggest|impl(?:y|ies)|demonstrat|highlight|reflect|signal)\w*"
    r"|\bwhich (?:is (?:related|part)|means|shows)\b",
    re.IGNORECASE,
)
_UP = r"(?:up|ris(?:e|en|ing)|rose|grow(?:n|ing|th)?|grew|higher|more|above|climb\w*|increas\w*)"
_DOWN = r"(?:down|fall(?:en|ing)?|fell|lower|less|below|drop\w*|reduc\w*|decreas\w*|declin\w*)"
_MOVES = rf"(?:{_UP}|{_DOWN}|better|worse|improv\w*|sav\w*|chang\w*|differ\w*)"
_NOT = re.compile(r"\b(?:not|no(?!\.)|never|without|none|nor|neither|cannot)\b|n['’]t\b", re.I)  # noqa: RUF001
# Typesetting, not words: quotation marks, dashes, and the dots of a quote that was cut short
_MARKS = str.maketrans(
    {"“": '"', "”": '"', "„": '"', "‘": "'", "’": "'", "–": "-", "—": "-", "…": ""}  # noqa: RUF001
)


_END = re.compile(r"[.!?]\s+(?=[A-Z\"])|\n(?=[•-])")  # of a sentence
_CELL = r"(?:\(?[-+]?\d[\d.,/+-]*\)?%?|[-–]|n\.?/?a\.?)"  # noqa: RUF001
_CELLS = re.compile(rf"(?:^|\s){_CELL}\s+{_CELL}\s*$")  # a line that ends in two cells of a table
_LAST_NUMBER = re.compile(  # but not "a loan of HUF 385", which goes on in the next line
    r"(?<!\b(?:of|by|to|in|at))(?<!\b(?:HUF|EUR|USD|and|for|was))(?<!\b(?:from|than|were|with))"
    r"\s(?!20\d\d$)\(?[-+]?\d[\d.,]*\)?%?$"
)
_PRINTED = 60  # letters: a shorter line is a heading, or the last one of a paragraph
LONGEST = 600  # letters of a quote


def problem(finding: Finding) -> str | None:
    """Say what is wrong with a finding, or return None."""
    if _is_cut(finding):
        return "the quote is only the end of a sentence"
    if not is_quoted(finding):
        return "the quote is not in the passage word for word"
    passage, sentence = finding.passage, finding.sentence
    if not sentence.strip():
        return "the sentence is empty"
    if (meaning := _MEANING.search(sentence)) and not _MEANING.search(finding.quote):
        return f"{meaning[0]!r} adds a meaning that the quote does not have"
    around = f"{passage.report} {passage.section} {passage.text}"
    quoted = _numbers(finding.quote)
    for number in _NUMBER.findall(_DAY.sub("", sentence)):
        known = _numbers(around) if _YEAR.fullmatch(number) else quoted
        if _plain(number) not in known | {str(passage.year)}:
            return f"{number} is not in the quote"
        if _is_a_change(number, finding.quote) and not re.search(
            rf"\b{_MOVES}\b", sentence, re.IGNORECASE
        ):
            return f"{number} is the size of a change in the quote, not an amount"
    if bool(_NOT.search(sentence)) != bool(negation := _NOT.search(finding.quote)):
        word = (negation or _NOT.search(sentence) or [""])[0]
        return f"{word!r} is only in one of quote and sentence"
    if {_direction(sentence), _direction(finding.quote)} == {"up", "down"}:
        return "the quote says the opposite direction"
    for unit, spellings in _UNITS.items():
        used = re.search(spellings, sentence, re.IGNORECASE)
        if used and not re.search(spellings, around, re.IGNORECASE):
            return f"the passage does not say {unit}"
    return None


def is_quoted(finding: Finding) -> bool:
    """Compare without spaces and hyphens, which the reading of a PDF puts into words.

    A row of a table may be quoted with its heading, so every line is looked for on its own.
    """
    text, quote = finding.passage.text, finding.quote
    lines = [line for line in quote.splitlines() if _letters(line).strip(".")]
    found = _span(text, quote) or (lines and all(_span(text, line) for line in lines))
    return bool(found) and not _is_cut(finding)


def whole_sentence(text: str, quote: str) -> str:
    """Add what is missing of the sentence that is quoted. A "not" can stand in it."""
    span = _span(text, quote)
    if span is None:
        return quote
    start, end = span
    lines = _Lines(text)
    if lines.is_row(end - 1):  # the next row says something else
        end = lines.end(end - 1)
    elif text[end - 1] not in ".!?":
        rest = _END.search(text, end)
        end = lines.before_a_row(end, rest.start() + 1 if rest else len(text))
    start = lines.beginning(start)
    longer = " ".join(text[start:end].split())
    return longer if (start, end) != span and len(longer) <= LONGEST else quote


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
            else re.search(r"[^\W\d_]-\n?\Z", before)  # "Non-" of "Non-current"
            or (re.search(r"[^\W\d_]\Z", before) and text[start].islower())
        )
        if not cut and not (text[end - 1].isdigit() and re.match(r"[.,]?\d", text[end:])):
            return start, end + (text[end : end + 1] == ".")
        at = letters.find(wanted, at + 1)
    return None


def _is_cut(finding: Finding) -> bool:
    """A passage can begin in the middle of a sentence. What is missing may turn its meaning."""
    text = finding.passage.text.strip()
    if re.match(r"[a-z]\)", text):  # a heading
        return False
    return text[:1].islower() and _letters(text).startswith(_letters(finding.quote)[:20])


def _direction(text: str) -> str:
    """ "up" or "down", or nothing if the text speaks of both or of none."""
    up, down = (re.search(rf"\b{words}\b", text, re.IGNORECASE) for words in (_UP, _DOWN))
    return "" if bool(up) == bool(down) else "up" if up else "down"


def _is_a_change(number: str, quote: str) -> bool:
    """ "HUF 7.4 billion down on the year before" became "EBITDA was HUF 7.4 billion"."""
    amount = rf"(?:[A-Z]{{3}}\s*|[€$]\s*)?[+-]?{re.escape(number)}(?![\d.,]*\d)"
    unit = r"\s*(?:%|percent|thousand|million|billion|bn|mn)?"
    return bool(
        re.search(rf"\b{_MOVES}\s+(?:by|of)\s+{amount}", quote, re.IGNORECASE)
        or re.search(
            rf"{amount}{unit}\s+(?:down|up|lower|higher|less|more|below|above)\b",
            quote,
            re.IGNORECASE,
        )
    )


def problems(reading: Reading) -> dict[str, str]:
    """Return each sentence that must not be shown, with the reason."""
    if reading.stated == "no":  # nothing of it is shown
        return {}
    return {f.sentence: reason for f in reading.findings if (reason := problem(f))}


def _letters(text: str) -> str:
    return _with_places(text)[0]


def _with_places(text: str) -> tuple[str, list[int]]:
    """The text without spaces and hyphens, and where each letter of it stands."""
    marks = [(letter, at) for at, sign in enumerate(text) for letter in _without_marks(sign)]
    kept = [
        (letter, at)
        for n, (letter, at) in enumerate(marks)
        if letter != "-"  # at the end of a printed line, a hyphen is not part of the word
        or not (0 < n < len(marks) - 1 and (marks[n - 1][0] + marks[n + 1][0]).isalpha())
    ]
    return "".join(letter for letter, _ in kept), [at for _, at in kept]


def _without_marks(sign: str) -> str:
    return "" if sign.isspace() else sign.translate(_MARKS).casefold()


def _plain(number: str) -> str:
    """Without separators, and 2.0 as 2."""
    number = number.replace(",", "")
    return number.rstrip("0").rstrip(".") if number.count(".") == 1 else number


def same_words(one: str, other: str) -> bool:
    """Say whether one quote holds the other."""
    a, b = _letters(one), _letters(other)
    return a in b or b in a


def says_the_same(one: str, other: str) -> bool:
    """Say whether two sentences from the same quote repeat each other."""
    first, second = ({*re.findall(r"\w+", text.casefold())} for text in (one, other))
    if _direction(one) != _direction(other):
        return False
    if _proper_names(one) - second and _proper_names(other) - first:  # "Slovakia" and "Croatia"
        return False
    a, b = (_numbers(_YEAR.sub("", text)) for text in (one, other))
    if a or b:
        return bool(a and b) and (a <= b or b <= a)
    return 2 * len(first & second) >= len(first | second)


def _proper_names(text: str) -> set[str]:
    """Words with a capital letter inside a sentence."""
    return {name.casefold() for name in re.findall(r"(?<=\s)[A-Z]\w+", text)}


def _numbers(text: str) -> set[str]:
    return {_plain(number) for number in _NUMBER.findall(text)}
