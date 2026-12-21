"""What a question says about a figure, and whether it is so.

"Why did it fall?" takes for granted that it fell, and "is it above 3?" can be answered with yes
or no. Code reads both from the words around the name of the line. Where it is not sure, it says
nothing: a correction of something that nobody said is worse than none.
"""

import re
from collections.abc import Sequence
from typing import Literal

from analyst.question import is_yes_or_no
from analyst.ratios import RATIOS, words
from analyst.types import Calculation, Change, Figure

Direction = Literal["rose", "fell"]

# Other names for a line that analysts use. Those of the ratios are in their definitions.
_USUAL = {
    "revenue": ("sales", "turnover"),
    "operating profit": ("EBIT", "profit from operation", "profit from operations"),
    "net profit": ("net income", "bottom line", "profit for the year"),
    "capital expenditure": ("capex",),
    "operating cash flow": ("cash flow from operations", "cash from operations"),
    "inventories": ("stocks",),
    "net finance result": (
        "net financial result", "net finance expense", "net finance income", "net finance cost",
    ),
    "total liabilities": ("liabilities",),
    "total debt": ("debt",),
    "debt to equity": ("debt to equity ratio",),
    "liabilities to equity": ("liabilities to equity ratio",),
}  # fmt: skip

_RISE = r"(?:ris(?:e|en|ing)|rose|grow(?:n|ing|th)?|grew|increas\w*|jump\w*|surg\w*|climb\w*)"
_FALL = r"(?:fall(?:en|ing)?|fell|drop\w*|shr[iau]nk\w*|decreas\w*|declin\w*|reduc\w*|plung\w*)"
_GO = r"(?:go|goes|going|went|gone)"
_MOVES: dict[Direction, str] = {
    "rose": rf"(?:{_RISE}|{_GO}\s+up)",
    "fell": rf"(?:{_FALL}|{_GO}\s+down)",
}
# Words that may stand between a line and its verb, as in "revenue in 2025 and why did it"
_BETWEEN = (
    r"(?:\s+(?:in|for|at|from|to|between|during|over|and(?=\s+20)|20\d\d|FY\s?\d\d|last|year|has"
    r"|have|had|so|so much|sharply|slightly|strongly|significantly))*\s+"
)
_NOT_CLAIMED = re.compile(
    r"\b(?:not|never|stop\w*|without|fail\w*|lack|which|whose|who|when|whether|or|loss(?:es)?"
    r"|deficit|outflow)\b|n['’]t\b",  # noqa: RUF001
    re.IGNORECASE,
)
_WHY = re.compile(r"\b(?:why|explain\w*|reasons?|because|due to|(?:caused?|drove|behind))\b", re.I)
# A verb, unless the question is about "the revenue growth"
_VERB = re.compile(r"^(?!.*\bgrowth\b).*\b(?:did|does|do|has|have)\b", re.IGNORECASE | re.DOTALL)
_MORE = r"(?:higher|larger|greater|bigger|more|above|over|exceeds?)"
_LESS = r"(?:lower|smaller|less|fewer|below|under)"
_SEVERAL = re.compile(r"\b(?:and(?!\s+20\d\d)|both|all|each|every|either)\b", re.IGNORECASE)


def names(line: str) -> list[str]:
    """What the app calls a line, and its other usual names, such as "leverage"."""
    meanings = [ratio.meaning for key, ratio in RATIOS.items() if words(key) == line]
    usual = [part.strip() for text in meanings for part in re.split(r",| or ", text)]
    return [line, *usual, *_USUAL.get(line, ())]


def all_names(figure: Figure) -> list[str]:
    """With the name as printed in the report."""
    level = figure.new if isinstance(figure, Change) else figure
    if isinstance(level, Calculation):
        return names(level.label)
    return [*names(words(level.item) if level.item else level.label), level.label]


def any_of(figure_names: Sequence[str]) -> str:
    """A pattern for any of these names. "Debt" is not found in "net debt"."""
    texts = []
    for text in sorted(set(figure_names), key=len, reverse=True):
        first = text.split()[0].casefold()
        longer = {"debt": r"(?<!\bnet )", "liabilities": r"(?<!current )"}.get(first, "")
        texts.append(longer + re.escape(text).replace(r"\ /\ ", r"\s*/\s*"))
    return rf"(?<!\w)(?:{'|'.join(texts)})"


def _line(change: Change) -> str:
    """The line itself, and not a side of a ratio, as in "net debt to EBITDA"."""
    return rf"(?<!/)(?<!/ )(?<!\bto ){any_of(all_names(change))}(?!\w)"


def premise(question: str, change: Change) -> Direction | None:
    """The direction that the question takes for granted, as in "why did it fall"."""
    why = bool(_WHY.search(question))
    if _NOT_CLAIMED.search(question) or change.direction is None:  # a loss can "increase"
        return None
    if is_yes_or_no(question) and not why:  # "Did it fall?" asks
        return None
    line = _line(change)
    owner = r"(?:the\s+|its\s+|their\s+|[\w-]+['’]s\s+)?"  # noqa: RUF001
    says = why or _VERB.search(question)  # "What was the revenue growth?" only names a figure
    found = [
        direction
        for direction, moves in _MOVES.items()
        if _has(rf"\b{moves}\s+(?:in|of)\s+{owner}{line}", question)
        or (says and _has(rf"{line}{_BETWEEN}{moves}", question))
    ]
    if not found and (since := _since(question, line, change)):
        return since
    return found[0] if len(found) == 1 else None


def asks_whether(question: str, change: Change) -> Direction | None:
    """The direction in "did it fall?", if yes or no can be the whole answer."""
    if not _is_simple(question) or change.direction is None or _WHY.search(question):
        return None
    if _has(r"\bby\s+(?:[a-z]+\s+){0,4}(?:[A-Z]{3}\s*)?\d", question):  # by more than 10%
        return None
    line = _line(change)
    for direction, moves in _MOVES.items():
        if _has(rf"{line}{_BETWEEN}{moves}", question):
            return direction
    return _since(question, line, change)


def _since(question: str, line: str, change: Change) -> Direction | None:
    """ "Lower in 2025 than in 2024", or the other way round."""
    found = re.search(
        rf"{line}(?P<before>.*?)\b(?:(?P<more>{_MORE})|{_LESS})\b(?P<between>.*?)\bthan\b"
        r"\s+(?:it was\s+)?(?:in\s+)?(?P<after>20\d\d|(?:the|a|last|prior|previous)\s+[\w ]*year)",
        question,
        re.IGNORECASE,
    )
    if not found:
        return None
    after = found["after"]
    earlier = not after.isdigit() or int(after) == change.old.year
    if not earlier and int(after) != change.new.year:
        return None
    return "rose" if bool(found["more"]) == earlier else "fell"


def asks_about_limit(question: str, limit: str) -> str:
    """ "above" or "below", if the question asks whether something is above or below this number."""
    if not _is_simple(question):
        return ""
    number = rf"\s+(?:a\s+|the\s+)?{re.escape(limit)}(?![\d.]*\d)"
    if _has(rf"\b(?:{_MORE}|at least)(?:\s+than)?{number}", question):
        return "above"
    return "below" if _has(rf"\b(?:{_LESS}|at most)(?:\s+than)?{number}", question) else ""


def asks_about_order(question: str, one: Sequence[str], other: Sequence[str]) -> bool | None:
    """Whether the question asks if the first is higher than the second. None if it does not."""
    if not _is_simple(question):
        return None
    more, less = _has(rf"\b{_MORE}\b", question), _has(rf"\b{_LESS}\b", question)
    middle = re.search(r"\bthan\b", question, re.IGNORECASE) or re.search(
        r"\b(?:exceeds?|above|below)\b", question, re.IGNORECASE
    )
    if more == less or not middle:
        return None
    sides = question[: middle.start()], question[middle.end() :]
    where = [[_has(_name(names_), side) for side in sides] for names_ in (one, other)]
    if where == [[True, False], [False, True]]:
        return more
    return less if where == [[False, True], [True, False]] else None


def asks_about_sign(question: str) -> str:
    """ "positive" or "negative" """
    if not _is_simple(question):
        return ""
    positive = _has(r"\b(?:positive|profitable|above zero|make a profit)\b", question)
    negative = _has(r"\b(?:negative|loss|below zero)\b", question)
    return "" if positive == negative else "positive" if positive else "negative"


def _is_simple(question: str) -> bool:
    """One question to be answered with yes or no, about one thing, without a "not"."""
    negated = _has(r"\b(?:not|never|without)\b|n['’]t\b", question)  # noqa: RUF001
    return is_yes_or_no(question) and not negated and not _SEVERAL.search(question)


def _name(figure_names: Sequence[str]) -> str:
    return rf"{any_of(figure_names)}(?:['’]?s)?(?!\w)"  # noqa: RUF001


def _has(text: str, question: str) -> bool:
    return bool(re.search(text, question, re.IGNORECASE))


def last_ratio(text: str) -> str:
    """The ratio that is named last. A limit after it is about this one."""
    found = [
        (match.end(), len(match[0]), words(key))
        for key in RATIOS
        for match in re.finditer(_name(names(words(key))), text, re.IGNORECASE)
    ]
    return max(found)[2] if found else ""


# In these, the name of a line is only a part of what is asked for.
_PART_BEFORE = re.compile(
    r"(?:\b(?:share|part|proportion|percentage|percent|cost|%)\s+of\s+(?:the\s+|its\s+|[\w-]+['’]s\s+)?"  # noqa: RUF001
    r"|\bper\s+|\bto\s+)$",
    re.IGNORECASE,
)
_PART_AFTER = re.compile(
    r"\s+(?:per|to|by|conversion|cycle|flow|margin|turnover|coverage|yield|ratio)\b",
    re.IGNORECASE,
)


def is_named(question: str, figure: Figure) -> bool:
    """Say whether the question asks for this line itself, and not for a part or a multiple."""
    return any(
        not _PART_BEFORE.search(question[: found.start()])
        and not _PART_AFTER.match(question[found.end() :])
        for found in re.finditer(_name(all_names(figure)), question, re.IGNORECASE)
    )
