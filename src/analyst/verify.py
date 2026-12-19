"""Checks a draft before anyone sees it. No model is involved.

The draft points to figures with references such as [f1]. Code replaces them afterwards, so a
number the model typed itself is always a mistake.
"""

import re
from collections.abc import Mapping

from analyst.types import Fact, Figure

REFERENCE = re.compile(r"\[(f\d+)\]")
_SENTENCE_END = re.compile(r"(?<=[.!?])\s+")
_YEAR = re.compile(r"\b20\d\d\b")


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
    rest = _YEAR.sub("", REFERENCE.sub("", sentence))
    if digits := re.search(r"\d[\d.,]*", rest):
        return f"{digits.group()!r} is typed as a number; use a reference such as [f1]"
    return None


def problems(draft: str, facts: Mapping[str, Figure]) -> dict[str, str]:
    """Return each sentence that must not be shown, with the reason."""
    found = {s: reason for s in sentences(draft) if (reason := problem(s, facts))}
    if not found and facts and not REFERENCE.search(draft):
        found[draft] = "it uses none of the figures"
    return found
