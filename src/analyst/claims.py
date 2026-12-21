"""What a question says about a figure, and whether it is so.

"Did it fall?" can be answered with yes or no, and "why did it fall?" takes for granted that it
fell. Code recognises such questions by their whole form. A list of words was not enough: "Did it
fall more than theirs?" and "why did it fall short of the plan?" have the same words and ask for
something else. For every other form code says nothing, and the answer has only the figures.
"""

import re
from collections.abc import Iterable, Sequence
from typing import Literal, get_args

from analyst.question import means_ebit
from analyst.ratios import RATIOS, words
from analyst.types import Calculation, Change, Fact, Figure, Item

Direction = Literal["rose", "fell"]
Level = Fact | Calculation  # a value of one year

# Other names for a line that analysts use. Those of the ratios are in their definitions as well.
_USUAL = {
    "revenue": ("sales", "turnover"),
    "operating profit": ("EBIT", "profit from operation", "profit from operations"),
    "profit before tax": ("pre-tax profit", "pretax profit", "profit before taxes"),
    "net profit": ("net income", "bottom line", "profit for the year"),
    "earnings per share": ("EPS",),
    "capital expenditure": ("capex",),
    "dividends paid": ("dividends",),
    "property plant equipment": ("PP&E", "property, plant and equipment"),
    "operating cash flow": ("cash flow from operations", "cash from operations"),
    "free cash flow": ("FCF",),
    "inventories": ("stocks",),
    "net finance result": (
        "net financial result", "net finance expense", "net finance income", "net finance cost",
    ),
    "total liabilities": ("liabilities",),
    "total debt": ("debt", "loans and borrowings", "borrowings"),
    "debt to equity": ("debt to equity ratio",),
    "liabilities to equity": ("liabilities to equity ratio",),
    "return on equity": ("ROE",),
    "effective tax rate": ("tax rate",),
    "EBITDA to interest paid": ("interest coverage",),
}  # fmt: skip
_NOT_LINES = ("FFO", "CFO", "RCF", "FOCF")  # known quantities that the app does not have

# Parts of a question. After a verb comes nothing but a period, so nothing can change its meaning.
_RISE = (
    r"(?:rise|risen|rising|rose|grow|grown|growing|grew|increas(?:e|ed|ing)|(?:go|gone|going) up)"
)
_FALL = (
    r"(?:fall|fallen|falling|fell|drop(?:ped|ping)?|shrink|shrunk|shrinking|decreas(?:e|ed|ing)"
    r"|declin(?:e|ed|ing)|(?:go|gone|going) down)"
)
_MOVES: dict[Direction, tuple[str, str]] = {  # as a verb and as a noun
    "rose": (_RISE, r"(?:rise|increase|growth|jump|surge)"),
    "fell": (_FALL, r"(?:fall|drop|decrease|decline|reduction)"),
}
_HOW = r"(?:\s+(?:so|so much|sharply|slightly|strongly|significantly|steeply))?"
_ASKS = r"(?:did|does|do|has|have|is|are|was|were)"
_YEARS = (  # "in 2024 and 2025" means each of them, and "over 2024" can mean "against 2024"
    r"(?:\s+(?:(?:at|by|in|for|during)\s+)?(?:the\s+)?(?:(?:year[\s-]end|end)\s+(?:of\s+)?)?"
    r"(?P<{0}a>20\d\d)"
    r"|\s+(?:(?:from|between|over|in)\s+)?(?P<{0}c>20\d\d)"
    r"(?:\s+to\s+|\s*-\s*|(?<=between 20\d\d)\s+and\s+)(?P<{0}b>20\d\d))?"
)
_BEFORE = (
    r"(?:(?:(?:it was\s+)?(?:in|for)\s+)?(?:(?P<than>20\d\d)"
    r"|(?:the\s+)?(?:last|prior|previous)\s+year"
    r"|the\s+year\s+before)|a\s+year\s+(?:ago|before|earlier))"
)
_WHY = (
    r"(?:what\s+(?:caused|drove|explains|explained|is behind|was behind|led to|(?:is|are|was|were)"
    r"\s+the\s+(?:reasons?|causes?)\s+(?:for|of|behind))|(?:(?:can|could)\s+you\s+)?(?:please\s+)?explain"
    r"|why)"
)
_MORE = r"(?:higher|larger|greater|bigger|more)"
_LESS = r"(?:lower|smaller|less)"
# Only this may follow. Anything else can name another year or quantity, or take the claim back.
_TAIL = (
    r"(?:\s*[,?.;]?\s*(?:and\s+)?(?:why|by\s+how\s+much|how\s+much|what\s+(?:follows\s+from\s+(?:it|this|that)"
    r"|(?:does|did)\s+(?:it|this|that)\s+mean|(?:drove|caused|explains)\s+(?:it|this|that)"
    r"|(?:is|are|was|were)\s+the\s+(?:main\s+)?(?:reasons?|causes?|drivers?))))?"
)
_AT_LEAST = r"(?:at least|no\s+(?:less|lower|smaller)\s+than)"
_AT_MOST = r"(?:at most|no\s+(?:more|higher|larger|greater)\s+than)"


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


def _claimed(figure: Figure) -> list[str]:
    """The names under which a question can say something about the value of a figure."""
    return _not_turned(all_names(figure))


def _not_turned(line: Iterable[str]) -> list[str]:
    """Without names that turn the sign: if the net finance result falls, the cost rises."""
    turned = re.compile(
        r"net financ\w+ (?:cost|expense|loss)|financ\w+ (?:cost|expense)s?, net", re.I
    )
    return [name for name in line if not turned.match(name)]


def premise(question: str, change: Change) -> Direction | None:
    """The direction that the question takes for granted, as in "why did it fall"."""
    line = _of(change.company, _claimed(change))
    for direction, (verb, noun) in _MOVES.items():
        if (
            _fits(
                rf"(?:why|(?:by\s+)?how\s+much)\s+{_ASKS}\s+{line}{_period('x')}(?:\s+been)?\s+{verb}"
                rf"{_HOW}{_period()}{_TAIL}",
                question,
                change,
            )
            or _fits(
                rf"{_WHY}\s+the\s+{noun}\s+(?:in|of)\s+{line}{_period()}{_TAIL}", question, change
            )
            or _fits(rf"{_WHY}\s+{line}\s+{noun}{_period()}{_TAIL}", question, change)
            or _fits(
                rf"(?:is|was)\s+the\s+{noun}\s+(?:in|of)\s+{line}{_period()}"
                r"\s+(?:due to|caused by|because of|explained by)\s.*",
                question,
                change,
            )
        ):
            return direction
    return _compared(rf"why\s+(?:is|are|was|were)\s+{line}", _TAIL, question, change)


def asks_whether(question: str, change: Change) -> Direction | None:
    """The direction in "did it fall?"."""
    line = _of(change.company, _claimed(change))
    for direction, (verb, noun) in _MOVES.items():
        asked = rf"{_ASKS}\s+{line}{_period('x')}(?:\s+been)?\s+{verb}{_period()}"
        there = rf"(?:is|was)\s+there\s+an?\s+{noun}\s+(?:in|of)\s+{line}{_period()}"
        if _fits(asked, question, change) or _fits(there, question, change):
            return direction
    return _compared(rf"(?:is|are|was|were)\s+{line}", "", question, change)


def _compared(start: str, tail: str, question: str, change: Change) -> Direction | None:
    """ "Is it up?", "was it lower in 2025 than in 2024?", or the other way round."""
    if _fits(rf"{start}{_period('x')}\s+up{_period()}{tail}", question, change):
        return "rose"
    if _fits(rf"{start}{_period('x')}\s+down{_period()}{tail}", question, change):
        return "fell"
    found = re.fullmatch(
        rf"{start}{_period('x')}\s+(?:(?P<more>{_MORE})|{_LESS}){_period()}\s+than\s+{_BEFORE}{tail}",
        _plain(question),
        re.IGNORECASE,
    )
    if not found or found["xb"] or found["b"]:
        return None
    first, other = found["xa"] or found["a"], found["than"]
    old, new = str(change.old.year), str(change.new.year)
    if (first or new, other or old) == (new, old):
        return "rose" if found["more"] else "fell"
    if (first, other) == (old, new):
        return "fell" if found["more"] else "rose"
    return None


def asks_about_limit(question: str, ratio: Level, limit: str) -> tuple[str, ...]:
    """The words that would mean yes, or none if the question does not ask about this limit."""
    line = _of(ratio.company, _claimed(ratio))
    start = (
        rf"(?:(?:is|are|was|were|does|did)\s+{line}{_period('x')}(?:\s+still)?"
        rf"|(?:does|did|has)\s+{_owner(ratio.company)}\s+have\s+an?\s+{_any_of(_claimed(ratio))})"
    )
    number = rf"\s+(?:a\s+|the\s+)?{re.escape(limit)}\s*(?:%|percent|x|times)?{_period()}"
    for compared, holds in (
        (rf"(?:above|over|exceed|{_MORE} than)", ("above",)),
        (rf"(?:below|under|{_LESS} than)", ("below",)),
        (_AT_LEAST, ("above", "about")),
        (_AT_MOST, ("below", "about")),
    ):
        if _fits_level(rf"{start}\s+{compared}{number}", question, ratio):
            return holds
    return ()


def asks_about_companies(question: str, one: Level, other: Level) -> bool | None:
    """Whether the first company has more, if the question asks which way round it is."""
    lines = _any_of(_claimed(one) + _claimed(other))
    for first, second in ((one, other), (other, one)):
        owned, owner = _of(first.company, _claimed(first)), _owner(first.company)
        rival = rf"(?:that of\s+)?{_owner(second.company)}(?:\s+{lines})?{_period()}"
        for word, more in ((_MORE, True), (_LESS, False)):
            forms = [
                rf"(?:is|are|was|were)\s+{owned}{_period('x')}\s+{word}\s+than\s+{rival}",
                rf"(?:did|does|do)\s+{owner}\s+(?:have|pay)\s+(?:an?\s+)?{word}\s+{lines}"
                rf"\s+than\s+{rival}",
            ]
            if more:
                forms.append(rf"(?:did|does|do)\s+{owned}\s+exceed\s+{rival}")
            if any(_fits_level(form, question, one) for form in forms):
                return more == (first is one)
    return None


def asks_about_lines(question: str, level: Level, one: str, other: str) -> bool | None:
    """Whether the first line of a company is higher than the second one, if that is asked."""
    for first, second in ((one, other), (other, one)):
        line = _of(level.company, _not_turned(names(first)))
        rival = rf"(?:its\s+|their\s+|the\s+)?{_any_of(_not_turned(names(second)))}{_period()}"
        for word, short, more in (
            (_MORE, r"(?:above|over|exceed)", True),
            (_LESS, r"(?:below|under)", False),
        ):
            forms = (
                rf"(?:is|are|was|were|does|do|did)\s+{line}{_period('x')}"
                rf"\s+(?:{word}\s+than|{short})\s+{rival}",
                rf"(?:does|did|do)\s+{_owner(level.company)}\s+have\s+{word}"
                rf"\s+{_any_of(_not_turned(names(first)))}\s+than\s+{rival}",
            )
            if any(_fits_level(form, question, level) for form in forms):
                return more == (first == one)
    return None


def asks_about_sign(question: str, level: Level) -> str:
    """ "positive" or "negative" """
    line = _of(level.company, _claimed(level))
    for sign, more in (("positive", "above"), ("negative", "below")):
        asked = rf"(?:is|was|are|were)\s+{line}{_period('x')}\s+(?:{sign}|{more} zero){_period()}"
        if _fits_level(asked, question, level):
            return sign
    if isinstance(level, Fact) and level.item == "net_profit":
        owner = _owner(level.company)
        for sign, made in (("positive", "profit"), ("negative", "loss")):
            asked = (
                rf"(?:did|does|is|has)\s+{owner}\s+mak(?:e|ing)\s+a\s+(?:net\s+)?{made}{_period()}"
            )
            if _fits_level(asked, question, level):
                return sign
        if _fits_level(rf"(?:is|was)\s+{owner}\s+profitable{_period()}", question, level):
            return "positive"
    return ""


def _period(name: str = "") -> str:
    return _YEARS.format(name)


def _fits(form: str, question: str, change: Change) -> bool:
    """The whole question has this form, and its years are those of the change."""
    found = re.fullmatch(form, _plain(question), re.IGNORECASE)
    if not found:
        return False
    old, new = str(change.old.year), str(change.new.year)
    given = {key: year for key, year in found.groupdict().items() if year}
    before = str(change.new.year - 1)  # "in 2025" means against the year before
    return all(
        (year, old) == (new, before) if key in ("xa", "a") else year == (new if "b" in key else old)
        for key, year in given.items()
    )


def _fits_level(form: str, question: str, level: Level) -> bool:
    found = re.fullmatch(form, _plain(question), re.IGNORECASE)
    years = [year for key, year in found.groupdict().items() if year] if found else []
    return bool(found) and set(years) <= {str(level.year)}


def _plain(question: str) -> str:
    """Without the marks at the end, also in "Is it higher? 2025"."""
    text = re.sub(r"\?\s*(?=(?:in\s+)?20\d\d\W*$)", " ", question.replace("’", "'"))  # noqa: RUF001
    return " ".join(text.split()).rstrip(" ?.!")


def _owner(company: str) -> str:
    return rf"(?:the\s+)?{re.escape(company)}(?:\s+group)?(?:'?s)?"


def _of(company: str, line: Iterable[str]) -> str:
    """The line of a company, or of nobody in particular."""
    owner, any_name = _owner(company), _any_of(line)
    return rf"(?:(?:{owner}|the|its|their)\s+)?{any_name}(?:\s+(?:of|at)\s+{owner})?"


def _any_of(line: Iterable[str]) -> str:
    texts = sorted({text.replace("’", "'") for text in line}, key=len, reverse=True)  # noqa: RUF001
    return rf"(?:{'|'.join(map(_spelled, texts))})"


def _spelled(name: str) -> str:
    """A name with spaces or hyphens, and "net debt/EBITDA" with or without spaces."""
    text = re.sub(r"\\ /\\ ", r"\\s*/\\s*", re.escape(name))
    return text.replace(r"\ ", r"[\s-]+").replace(r"\-", r"[\s-]?")


def places(line: Sequence[str], text: str) -> list[re.Match[str]]:
    """Every place where a line is named. "Debt" is not named in "net debt"."""
    whole = rf"(?<![\w&])(?<!\bnet )(?<!current ){_any_of(line)}(?:'?s)?(?!\w)"
    longer = rf"(?<![\w&]){_any_of([name for name in line if ' ' in name] or line)}(?:'?s)?(?!\w)"
    text = text.replace("’", "'")  # noqa: RUF001
    found = {
        match.span(): match
        for pattern in (whole, longer)
        for match in re.finditer(pattern, text, re.IGNORECASE)
    }
    return list(found.values())


def last_ratio(text: str) -> str:
    """The ratio that is named last. A limit after it is about this one."""
    found = [
        (match.end(), len(match[0]), words(key))
        for key in RATIOS
        for match in places(names(words(key)), text)
    ]
    return max(found)[2] if found else ""


# With these, the name of a line is only a part of what is asked for.
_PART_BEFORE = re.compile(
    r"\b(?:(?:share|part|proportion|percentage|percent|cost|%)\s+of\s+(?:the\s+|its\s+|[\w-]+'s\s+)?"
    r"|per\s+|(?<!happened )(?<!contributed )(?<!contribute )(?<!contributes )to\s+)$",
    re.IGNORECASE,
)
_PART_AFTER = re.compile(
    r"\s+(?:per|to|by(?!\s+year)|conversion|cycle|flow|margin|turnover|coverage|yield|ratio)\b",
    re.IGNORECASE,
)


def names_no_line(question: str) -> bool:
    """Say whether it names a quantity the app does not have, such as FFO."""
    return bool(places(_NOT_LINES, question))


def is_named(question: str, figure: Figure) -> bool:
    """Say whether the question asks for this line itself, and not for a part or a multiple."""
    text = question.replace("’", "'")  # noqa: RUF001
    return any(
        not _PART_BEFORE.search(text[: found.start()])
        and not _PART_AFTER.match(text[found.end() :])
        for found in places(all_names(figure), text)
    )


def is_similar(question: str, figure: Figure, figures: Sequence[Figure]) -> bool:
    """Not what is asked for: one side of a ratio, or EBITDA in place of EBIT."""
    if isinstance(figure, Calculation) and figure.signs:  # worked out for this very question
        return False
    has_ebit = any("operating" in all_names(other)[0] for other in figures)
    ebitda = means_ebit(question) and "EBITDA" in all_names(figure)[0] and not has_ebit
    return ebitda or bool(ratio_with(question, figure, figures))


def ratio_with(question: str, figure: Figure, figures: Sequence[Figure]) -> str:
    """The ratio that is asked for, such as "FFO / net debt", if this is only one side of it.

    "Sales/revenues" is not one: only names of other quantities count as the other side.
    """
    found_names = {name for other in figures for name in all_names(other)}
    lines = [*map(words, get_args(Item)), *map(words, RATIOS)]
    others = [name for line in lines for name in names(line) if name not in found_names]
    side, other = _any_of(all_names(figure)), _any_of([*others, *_NOT_LINES])
    short = _any_of(_NOT_LINES)
    found = re.search(
        rf"(?<!\w)(?:{other}\s*/\s*{side}|{side}\s*/\s*{other}|{short}\s+to\s+{side})(?!\w)",
        question,
        re.IGNORECASE,
    )
    if not found or is_named(question.replace(found[0], ""), figure):
        return ""
    return found[0]
