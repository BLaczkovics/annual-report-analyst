"""What can be said about figures without giving them: which rose, which is higher, and so on.

Code compares the values, so every statement is true. The model only chooses the one that answers
the question. When it wrote such sentences itself, it called a debt of 0.76 times equity "higher
than equity", and a rise "a fall" because the question said so.
"""

import re
from collections.abc import Iterator, Sequence
from decimal import Decimal
from itertools import combinations, pairwise

from analyst import question as question_
from analyst.ratios import RATIOS, words
from analyst.types import PAYMENTS, Calculation, Change, Fact, Figure, Item

Level = Fact | Calculation  # a value of one year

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
_NUMBER = re.compile(r"(?<![\w.,])(\d+(?:\.\d+)?)\s*(%|percent|x\b|times\b)?(?![\w,]|\.\d)")


def name(figure: Figure) -> str:
    """What the app calls a line or a ratio, the same for every company."""
    if isinstance(figure, Change):
        return name(figure.new)
    if isinstance(figure, Fact):
        return words(figure.item) if figure.item else figure.label
    return figure.label


def are(text: str) -> str:
    plural = text.endswith("s") or text in ("dividends paid",)
    return "were" if plural else "was"


def statements(figures: Sequence[Figure], question: str = "") -> list[str]:
    """Everything that may answer a question about these figures, without repeating itself."""
    changes = [figure for figure in figures if isinstance(figure, Change)]
    levels = [figure for figure in figures if not isinstance(figure, Change)]
    ends = list({id(end): end for c in changes for end in (c.old, c.new)}.values())
    found = [moved(change) for change in changes]
    found += _over_years(levels)
    found += _between_companies(levels or [change.new for change in changes])
    if _compares(question):
        found += _within_a_company(levels)
    for level in levels or ends:
        found += _alone(level, question)
    return list(dict.fromkeys(found))


def _compares(question: str) -> bool:
    return question_.is_yes_or_no(question) or bool(_COMPARES.search(question))


def _size(level: Level) -> Decimal:
    """Payments are printed as negative numbers, and a higher payment is the larger one."""
    paid = isinstance(level, Fact) and level.item in PAYMENTS
    return abs(level.value) if paid else level.value


def moved(change: Change) -> str:
    return _moved(change.old, change.new)


def _moved(old: Level, new: Level) -> str:
    before, after = _size(old), _size(new)
    verb = "rose" if after > before else "fell" if after < before else "did not change"
    if min(before, after) < 0 and verb != "did not change" and name(new) not in _SIGNED:
        verb = "changed"  # of a cash outflow, "rose" could mean both
    return f"{new.company}'s {name(new)} {verb} from {old.year} to {new.year}."


def _over_years(levels: Sequence[Level]) -> Iterator[str]:
    lines: dict[tuple[str, str], list[Level]] = {}
    for level in levels:
        lines.setdefault((level.company, name(level)), []).append(level)
    for line in lines.values():
        line.sort(key=lambda level: level.year)
        if len(line) > 2:
            yield _moved(line[0], line[-1])
        for old, new in pairwise(line):
            yield _moved(old, new)


def _between_companies(levels: Sequence[Level]) -> Iterator[str]:
    for a, b in combinations(levels, 2):
        if a.company == b.company or (a.year, name(a)) != (b.year, name(b)):
            continue
        high, low = (a, b) if _size(a) >= _size(b) else (b, a)
        word = "the same as" if _size(a) == _size(b) else "higher than"
        what = name(high)
        yield f"{high.company}'s {what} {are(what)} {word} {low.company}'s in {high.year}."


def _within_a_company(levels: Sequence[Level]) -> Iterator[str]:
    def is_money(level: Level) -> bool:
        return isinstance(level, Fact) or level.unit == "money"

    amounts = [level for level in levels if is_money(level)]
    if len(amounts) > 6:  # nobody asks for a comparison of everything with everything
        return
    for a, b in combinations(amounts, 2):
        if (a.company, a.year) != (b.company, b.year) or name(a) == name(b):
            continue
        if {_kind(a), _kind(b)} == {"per share", "amount"}:
            continue
        high, low = (a, b) if _size(a) >= _size(b) else (b, a)
        yield _higher(high.company, high.year, name(high), name(low), _size(a) == _size(b))


def _kind(level: Level) -> str:
    share = isinstance(level, Fact) and level.item == "earnings_per_share"
    return "per share" if share else "amount"


def _higher(company: str, year: int, high: str, low: str, same: bool = False) -> str:
    word = "the same as" if same else "higher than"
    return f"{company}'s {high} {are(high)} {word} its {low} in {year}."


def _alone(level: Level, question: str) -> Iterator[str]:
    """What one value says: its sign, the two sides of a ratio, or a limit that was asked about."""
    what, company, year = name(level), level.company, level.year
    if _compares(question) and isinstance(level, Calculation) and level.unit == "times":
        ratio = next(ratio for key, ratio in RATIOS.items() if words(key) == level.label)
        top, bottom = _sum(ratio.plus, ratio.minus), _sum(ratio.divided_by)
        high, low = (top, bottom) if level.value >= 1 else (bottom, top)
        yield _higher(company, year, high, low, level.value == 1)
    if isinstance(level, Calculation) and level.unit != "money":
        factor = 100 if level.unit == "percent" else 1
        for number, unit in _NUMBER.findall(question):
            percent = unit in ("%", "percent")
            if re.fullmatch(r"20\d\d", number) or percent != (level.unit == "percent"):
                continue
            limit, value = Decimal(number), level.value * factor
            word = "above" if value > limit else "below" if value < limit else "exactly"
            sign = "%" if percent else ""
            yield f"{company}'s {what} {are(what)} {word} {number}{sign} in {year}."
    elif what in _SIGNED and (level.value < 0 or (level.value and _ABOUT_A_SIGN.search(question))):
        sign = "positive" if level.value > 0 else "negative"
        yield f"{company}'s {what} {are(what)} {sign} in {year}."


def _sum(plus: Sequence[Item], minus: Sequence[Item] = ()) -> str:
    """The name of a sum, such as "EBITDA", or its parts."""
    for key, ratio in RATIOS.items():
        if not ratio.divided_by and (ratio.plus, ratio.minus) == (tuple(plus), tuple(minus)):
            return words(key)
    return " minus ".join([" plus ".join(map(words, plus)), *map(words, minus)])
