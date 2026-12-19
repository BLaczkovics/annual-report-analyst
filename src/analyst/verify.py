"""Checks a draft before anyone sees it. No model is involved.

The draft points to figures with references such as [f1]. Code replaces them afterwards, so a
number the model typed itself is always a mistake.
"""

import re
from collections.abc import Mapping

from analyst.types import Change, Fact, Figure

REFERENCE = re.compile(r"\[(f\d+)\]")
_SENTENCE_END = re.compile(r"(?<=[.!?])\s+")
_YEAR = re.compile(r"\b20\d\d\b")
_YEARS_AFTER = re.compile(
    r"(?:\s+(?:for|at|of|by)\s+[A-Z][\w&-]*)?\s+(?:\(|(?:in|for|at the end of)\s+)"
    r"(20\d\d(?:(?:,|,? and)\s+20\d\d)*)\b"
)


def sentences(draft: str) -> list[str]:
    return [sentence for sentence in _SENTENCE_END.split(draft.strip()) if sentence]


def problem(sentence: str, facts: Mapping[str, Figure]) -> str | None:
    """Say what is wrong with a sentence, or return None."""
    for reference in REFERENCE.findall(sentence):
        if reference not in facts:
            return f"[{reference}] does not exist"
        fact = facts[reference]
        if isinstance(fact, Fact) and fact.status == "failed":
            return f"[{reference}] failed its checks and must not be used"
    if mistake := _wrong_company(sentence, facts) or _wrong_year(sentence, facts):
        return mistake
    rest = _YEAR.sub("", REFERENCE.sub("", sentence))
    if digits := re.search(r"\d[\d.,]*", rest):
        return f"{digits.group()!r} is typed as a number; use a reference such as [f1]"
    return None


def _wrong_company(sentence: str, facts: Mapping[str, Figure]) -> str | None:
    """Find a figure beside the name of another company.

    A name right after the figure counts ("[f1] for MOL"), else those since the figure before it,
    else the ones before that. Where two names are meant together, either may be right.
    """
    known = "|".join(sorted({re.escape(figure.company) for figure in facts.values()}))
    name = re.compile(rf"(?<!\w)(?:{known})(?!\w)")
    after = re.compile(rf"\s*(?:for|at|of|by)\s+({known})(?!\w)")
    named: list[str] = []
    end = 0
    for match in REFERENCE.finditer(sentence):
        named = name.findall(sentence, end, match.start()) or named
        end = match.end()
        owner = facts[match[1]].company
        own = [follows[1]] if (follows := after.match(sentence, end)) else named
        if own and owner not in own:
            return f"{match[0]} belongs to {owner}, not to {own[-1]}"
    return None


def _wrong_year(sentence: str, facts: Mapping[str, Figure]) -> str | None:
    """Find a figure with another year right after it ("[f1] in 2025", "[f1] for MOL in 2025")."""
    for match in REFERENCE.finditer(sentence):
        figure = facts[match[1]]
        follows = _YEARS_AFTER.match(sentence, match.end())
        if follows and not isinstance(figure, Change):
            years = _YEAR.findall(follows[1])
            if str(figure.year) not in years:
                return f"{match[0]} is for {figure.year}, not for {years[0]}"
    return None


def problems(draft: str, facts: Mapping[str, Figure]) -> dict[str, str]:
    """Return each sentence that must not be shown, with the reason."""
    found = {s: reason for s in sentences(draft) if (reason := problem(s, facts))}
    if not found and facts and not REFERENCE.search(draft):
        found[draft] = "it uses none of the figures"
    return found
