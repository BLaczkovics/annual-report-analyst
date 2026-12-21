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
    "million": r"million|\bmn?\b",
    "billion": r"billion|\bbn\b",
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
# Typesetting, not words: quotation marks, dashes, and the dots of a quote that was cut short
_MARKS = str.maketrans(
    {"“": '"', "”": '"', "„": '"', "‘": "'", "’": "'", "–": "-", "—": "-", "…": ""}  # noqa: RUF001
)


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
    text = _letters(finding.passage.text)
    lines = [_letters(line).strip(".") for line in finding.quote.splitlines()]
    lines = [line for line in lines if line]
    return bool(lines) and all(line in text for line in lines) and not _is_cut(finding)


def _is_cut(finding: Finding) -> bool:
    """A passage can begin in the middle of a sentence. What is missing may turn its meaning."""
    text = finding.passage.text.strip()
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
    text = re.sub(r"\s+", "", text.translate(_MARKS)).casefold()
    return re.sub(r"(?<=[a-z])-(?=[a-z])", "", text)  # at the end of a printed line


def _plain(number: str) -> str:
    return number.replace(",", "")


def _numbers(text: str) -> set[str]:
    return {_plain(number) for number in _NUMBER.findall(text)}
