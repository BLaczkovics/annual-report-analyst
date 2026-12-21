"""What can be said about figures without giving them: which rose, which is higher, and so on.

Code compares the values, so every statement is true. The model only chooses the one that answers
the question. When it wrote such sentences itself, it called a debt of 0.76 times equity "higher
than equity", and a rise "a fall" because the question said so.
"""

import re
from collections.abc import Iterator, Sequence
from decimal import Decimal
from itertools import combinations, pairwise
from typing import Literal

from analyst import claims
from analyst.claims import Level
from analyst.question import is_yes_or_no
from analyst.ratios import RATIOS, words
from analyst.types import Calculation, Change, Fact, Figure, Item

Reply = Literal["Yes", "No", ""]
HIGHER, LARGER, SAME = "higher than", "larger than", "the same as"
_MOVED = ("rose", "fell")

# Profits and cash flows, for which a sign alone can be the answer
_SIGNED = {
    "operating profit", "profit before tax", "net profit", "net profit to owners",
    "operating cash flow", "cash flow before working capital", "equity", "working capital",
    "free cash flow", "net debt", "EBITDA", "net finance result",
}  # fmt: skip
_ABOUT_A_SIGN = re.compile(
    r"\b(?:positive|negative|loss|profitable|(?:below|above) zero|make a profit)\b", re.IGNORECASE
)
_COMPARES = re.compile(
    r"\b(?:higher|lower|larger|smaller|greater|more|less|exceeds?|above|below|vs|versus|compar\w*)\b",
    re.IGNORECASE,
)
_LIMIT = re.compile(
    r"(?P<than>\b(?:above|below|over|under|exceeds?|at least|at most"
    r"|(?:more|less|higher|lower|greater|smaller)\s+than)\s+(?:a\s+|the\s+)?)?(?<![\w.,-])(?P<number>-?\d+(?:\.\d+)?)"
    r"\s*(?P<unit>%|percent\b|x\b|times\b)?(?!\w|[.,]\d|\s*(?:years|months|quarters|companies)\b)",
    re.IGNORECASE,
)
_SIZE_OF_A_CHANGE = re.compile(r"\bby\s+(?:\w+\s+){0,3}$", re.IGNORECASE)
_SINGULAR = ("net profit to owners",)
MOST_LINES = 5  # nobody asks for a comparison of everything with everything


def name(figure: Figure) -> str:
    """What the app calls a line or a ratio, the same for every company."""
    if isinstance(figure, Change):
        return name(figure.new)
    if isinstance(figure, Fact):
        return words(figure.item) if figure.item else figure.line or figure.label
    return figure.label


def are(text: str) -> str:
    plural = text.endswith("s") or text == "dividends paid"
    return "were" if plural and text not in _SINGULAR else "was"


def statements(figures: Sequence[Figure], question: str = "") -> list[str]:
    """Everything that may answer a question about these figures, without repeating itself."""
    return [*replies(figures, question)]


def replies(figures: Sequence[Figure], question: str) -> dict[str, Reply]:
    """The same, each with the yes or no that it gives to the question. Empty if it gives none."""
    changes = [figure for figure in figures if isinstance(figure, Change)]
    levels = [f for f in figures if not isinstance(f, Change) and not _is_no_name(f)]
    ends = [end for c in changes for end in (c.old, c.new) if end is c.new or _is_in(question, end)]
    found = [_moved(change, question) for change in changes]
    found += _over_years(levels, question)
    found += _between_companies(levels or [change.new for change in changes], question)
    if _compares(question):
        found += _within_a_company(levels, question)
    for level in levels or ends:
        found += _alone(level, question)
    return dict(found)


def _is_no_name(level: Level) -> bool:
    """A formula of both companies, or with a result below zero, reads badly in a sentence."""
    if not isinstance(level, Calculation) or not level.signs:
        return False
    return level.value < 0 or len({fact.company for fact in level.inputs}) > 1


def _is_in(question: str, level: Level) -> bool:
    return str(level.year) in question


def _compares(question: str) -> bool:
    return is_yes_or_no(question) or bool(_COMPARES.search(question))


def _reply(asked: object, true: object) -> Reply:
    return "" if asked in (None, "") else "Yes" if asked == true else "No"


def _size(level: Level) -> Decimal:
    """Payments are printed as negative numbers, and a higher payment is the larger one."""
    if isinstance(level, Fact) and level.is_turned:
        return abs(level.value)
    return level.value


def moved(change: Change) -> str:
    return _moved(change, "")[0]


def is_movement(statement: str) -> bool:
    """Whether a statement says how one figure moved, and compares it with no other one."""
    return re.search(r" from \d{4} to \d{4}\.$", statement) is not None


def is_hidden(change: Change) -> bool:
    """Both values look the same as they are printed, such as 3.9% and 3.9%."""
    old, new = change.old, change.new
    return change.unit != "money" and old.amount == new.amount and old.value != new.value


def _moved(change: Change, question: str) -> tuple[str, Reply]:
    old, new = change.old, change.new
    before, after = _size(old), _size(new)
    verb = "rose" if after > before else "fell" if after < before else "did not change"
    if is_hidden(change):
        verb = "hardly changed"
    elif min(before, after) < 0 and after != before and name(new) not in _SIGNED:
        verb = "changed"  # of a cash outflow, "rose" could mean both
    reply = _reply(claims.asks_whether(question, change), verb) if verb in _MOVED else ""
    return f"{new.company}'s {name(new)} {verb} from {old.year} to {new.year}.", reply


def _over_years(levels: Sequence[Level], question: str) -> Iterator[tuple[str, Reply]]:
    lines: dict[tuple[str, str], list[Level]] = {}
    for level in levels:
        lines.setdefault((level.company, name(level)), []).append(level)
    for line in lines.values():
        line.sort(key=lambda level: level.year)
        if len(line) > 2:
            yield _moved(Change(old=line[0], new=line[-1]), question)
        for old, new in pairwise(line):
            yield _moved(Change(old=old, new=new), question)


def _between_companies(levels: Sequence[Level], question: str) -> Iterator[tuple[str, Reply]]:
    for a, b in combinations(levels, 2):
        if a.company == b.company or (a.year, name(a)) != (b.year, name(b)):
            continue
        high, low, word = _order(a, b)
        # Of two outflows, "higher" could mean both, so code gives no yes or no.
        asked = claims.asks_about_companies(question, high, low) if word == HIGHER else None
        what = _called(high, word)
        text = f"{high.company}'s {what} {are(what)} {word} {low.company}'s in {high.year}."
        yield text, _reply(asked, True)


def _within_a_company(levels: Sequence[Level], question: str) -> Iterator[tuple[str, Reply]]:
    amounts = [level for level in levels if isinstance(level, Fact) or level.unit == "money"]
    if len({*map(name, amounts)}) > MOST_LINES:
        return
    for a, b in combinations(amounts, 2):
        if (a.company, a.year) != (b.company, b.year) or name(a) == name(b):
            continue
        if _is_per_share(a) != _is_per_share(b):
            continue
        high, low, word = _order(a, b)
        yield _sides(high, _called(high, word), _called(low, word), word, question)


def _order(a: Level, b: Level) -> tuple[Level, Level, str]:
    """The higher one first. Of two cash outflows, that is the one with more money paid."""
    if _size(a) == _size(b):
        return a, b, SAME
    outflows = max(_size(a), _size(b)) < 0 and not {name(a), name(b)} & _SIGNED
    high, low = (a, b) if (_size(a) > _size(b)) != outflows else (b, a)
    return high, low, LARGER if outflows else HIGHER


def _called(level: Level, word: str) -> str:
    return name(level).replace("cash flow", "cash outflow") if word == LARGER else name(level)


def _is_per_share(level: Level) -> bool:
    return isinstance(level, Fact) and level.item == "earnings_per_share"


def _sides(level: Level, high: str, low: str, word: str, question: str) -> tuple[str, Reply]:
    """Two lines of one company, or the two sides of a ratio."""
    asked = claims.asks_about_lines(question, level, high, low) if word == HIGHER else None
    text = f"{level.company}'s {high} {are(high)} {word} its {low} in {level.year}."
    return text, _reply(asked, True)


def _alone(level: Level, question: str) -> Iterator[tuple[str, Reply]]:
    """What one value says: its sign, the two sides of a ratio, or a limit that was asked about."""
    what, company, year = name(level), level.company, level.year
    if isinstance(level, Calculation) and level.unit != "money":
        limits = [*_limits(level, question)]
        for limit, sign in limits:
            value = level.value * (100 if sign else 1)
            decimals = max(1 if sign else 2, -int(Decimal(limit).as_tuple().exponent))
            word = "above" if value > Decimal(limit) else "below"
            if round(value, decimals) == Decimal(limit):  # as it is printed below
                word = "about"
            holds = claims.asks_about_limit(question, level, limit)
            reply: Reply = ""
            if holds and word != "about":
                reply = "Yes" if word in holds else "No"
            yield f"{company}'s {what} {are(what)} {word} {limit}{sign} in {year}.", reply
        if not limits and _compares(question) and level.unit == "times" and not level.signs:
            ratio = next(ratio for key, ratio in RATIOS.items() if words(key) == level.label)
            top, bottom = _sum(ratio.plus, ratio.minus), _sum(ratio.divided_by)
            high, low = (top, bottom) if level.value >= 1 else (bottom, top)
            yield _sides(level, high, low, SAME if level.value == 1 else HIGHER, question)
    elif what in _SIGNED and (level.value < 0 or (level.value and _ABOUT_A_SIGN.search(question))):
        sign = "positive" if level.value > 0 else "negative"
        reply = _reply(claims.asks_about_sign(question, level), sign)
        yield f"{company}'s {what} {are(what)} {sign} in {year}.", reply


def _limits(ratio: Calculation, question: str) -> Iterator[tuple[str, str]]:
    """Numbers that the question compares this ratio with, such as 3 in "above 3x"."""
    for found in _LIMIT.finditer(question):
        before, number, unit = question[: found.start()], found["number"], found["unit"] or ""
        percent = unit.casefold() in ("%", "percent")
        if (not found["than"] and not unit) or _SIZE_OF_A_CHANGE.search(before):
            continue
        if (not unit and re.fullmatch(r"20\d\d", number)) or percent != (ratio.unit == "percent"):
            continue
        if claims.last_ratio(before) in ("", ratio.label):
            yield number, "%" if percent else ""


def _sum(plus: Sequence[Item], minus: Sequence[Item] = ()) -> str:
    """The name of a sum, such as "EBITDA", or its parts."""
    for key, ratio in RATIOS.items():
        if not ratio.divided_by and (ratio.plus, ratio.minus) == (tuple(plus), tuple(minus)):
            return words(key)
    return " minus ".join([" plus ".join(map(words, plus)), *map(words, minus)])
