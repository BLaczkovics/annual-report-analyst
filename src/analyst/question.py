"""What code reads in a question itself, so that it does not depend on the model.

The model chooses the steps. Which years and companies the question names is written there for
everyone to see, and a model that takes another year gives a right figure for a wrong question.
"""

import re
from collections.abc import Iterable
from dataclasses import dataclass

_FULL = re.compile(r"(?<![\d.,])((?:19|20)\d\d)(?!\d|[.,]\d)")
_SECOND = re.compile(r"(20)(\d\d)\s*/\s*(\d\d)(?!\d)")  # 2024/25
_SHORT = re.compile(r"\bFY\s?'?(\d\d)(?:\s*/\s*(\d\d))?(?!\d)", re.IGNORECASE)  # FY24, FY24/25
_RANGE = re.compile(r"(\d{4})\s*(?:to|until|till|through|and|-|–)\s*(\d{4})", re.IGNORECASE)  # noqa: RUF001
_OPEN = re.compile(r"\b(?:since|from|after)\s+(?:FY\s?)?(\d{4})", re.IGNORECASE)
_PART_OF_A_YEAR = re.compile(
    r"(?<![a-z])(?:Q[1-4]|[1-4]Q|H[12]|[1-4]H|quarter(?:ly)?|half[- ]year"
    r"|(?:first|second) half)(?![a-z])",
    re.IGNORECASE,
)
_ADVICE = re.compile(
    r"\b(?:should|buy|sell|invest|recommend|will|predict|forecast|today|tomorrow|now|next)\b",
    re.IGNORECASE,
)
_DIRECTION = re.compile(
    r"\b(?:up|(?<!break )down|ris(?:e|en|ing)|rose|fall(?:en|ing)?|fell|grow(?:n|ing|th)?|grew"
    r"|trend|(?:improv|increas|decreas|declin|deteriorat|worsen)\w*)\b",
    re.IGNORECASE,
)
_YES_OR_NO = re.compile(
    r"(?:^|[.?!,:;]\s*|\band\s+)(?:is|are|was|were|do|does|did|has|have|had|can|could)\b",
    re.IGNORECASE,
)
_OPEN_ANSWER = re.compile(r"\b(?:or|which|how|what|why|who|when|where)\b", re.IGNORECASE)
_AVERAGE = r"\b(?:average|mean|median|cagr)\b"
_NOT_OF_IT = r"(?:and|or|with|by|for|that|cost|headcount)"  # "average headcount and equity"
_ALL_COMPANIES = re.compile(r"\b(?:both|each|two|all|companies)\b", re.IGNORECASE)
_OWNER = re.compile(r"((?:\bthe\s)?(?:[A-Z][\w&-]*\s)*[A-Z][\w&-]*)['’]s\b")  # noqa: RUF001
_FIRST_WORDS = frozenset(
    re.findall(
        r"\w+",
        "are can compare did do does give has have how is it let show tell that there was were what"
        " when where which who why",
    )
)
_NO_PERIOD = frozenset({"in", "the", "of", "at", "for", "a", "none", "year", "over", "and"})


@dataclass(frozen=True)
class Years:
    named: tuple[int, ...]  # as the question gives them
    meant: frozenset[int]  # with the years between, such as "since 2023"


def years(question: str, latest: int) -> Years:
    """Find 2024, FY24, 2024/25, "from 2023 to 2025" and "since 2023"."""
    text = _SHORT.sub(lambda m: " ".join(f"20{y}" for y in m.groups() if y), question)
    text = _SECOND.sub(r"\1\2 \1\3", text)
    named = [int(year) for year in _FULL.findall(text)]
    meant = set(named)
    for first, last in _RANGE.findall(text):
        meant |= set(range(int(first), int(last) + 1))
    if (start := _OPEN.search(text)) and int(start[1]) == max(named, default=0):
        meant |= set(range(int(start[1]), latest + 1))
    return Years(tuple(dict.fromkeys(named)), frozenset(meant))


def names_a_period(question: str, period: str) -> bool:
    """Say whether words for a period, as the model quotes them, are in the question."""
    return bool((_words(period) - _NO_PERIOD) & _words(question))


def parts_of_a_year(question: str) -> list[str]:
    """Find quarters and half-years. The statements hold full years only."""
    return _PART_OF_A_YEAR.findall(question)


def companies(question: str, known: Iterable[str]) -> list[str]:
    """The known companies the question names, also as "MOL's" or "mols"."""
    return [name for name in known if _pattern(name).search(question)]


def owners(question: str) -> list[str]:
    """Names in the question with an 's, such as OMV in "What was OMV's revenue?"."""
    found = []
    for name in _OWNER.findall(question):
        words = name.split()
        while words and words[0].casefold() in _FIRST_WORDS:  # "Is OMV's ...", "What's ..."
            words = words[1:]
        # "the Group" and "FY2025" are no names of companies.
        if words and words[0].casefold() != "the" and not re.search(r"\d\d", name):
            found.append(" ".join(words))
    return found


def asks_for_nothing(question: str, known: Iterable[str]) -> bool:
    """Say whether the question is empty, or nothing but names of companies."""
    for name in known:
        question = _pattern(name).sub("", question)
    return not _words(question)


def means_all_companies(question: str) -> bool:
    return bool(_ALL_COMPANIES.search(question))


def asks_for_a_direction(question: str) -> bool:
    """Say whether it is about up or down, which needs two years."""
    return bool(_DIRECTION.search(question))


def is_yes_or_no(question: str) -> bool:
    """Say whether yes or no can be an answer. "Is A or B higher?" and "which" ask for a name."""
    return bool(_YES_OR_NO.search(question)) and not _OPEN_ANSWER.search(question)


def asks_for_an_average(question: str, names: Iterable[str]) -> bool:
    """Say whether it is an average of this line, which the app does not work out."""
    line = rf"(?:{'|'.join(map(re.escape, names))})"
    before = rf"{_AVERAGE}\s+(?:(?!{_NOT_OF_IT}\b)[\w'’-]+\s+){{0,5}}{line}\b"  # noqa: RUF001
    years = r"(?:(?:in|for|from|over)\s+)?(?:20\d\d(?:\s*(?:-|–|to|and)\s*20\d\d)?[\s,]*)?"  # noqa: RUF001
    after = rf"{line}[\s,]*{years}average\b(?!\s+(?!(?:of|for|over|in)\b)\w)"
    return bool(re.search(rf"{before}|{after}", question, re.IGNORECASE))


def ratio_with(question: str, names: Iterable[str]) -> tuple[str, str] | None:
    """A ratio of which the line is only one side, as in "FFO / net debt", with the other side."""
    side = rf"(?:{'|'.join(map(re.escape, names))})"
    found = re.search(
        rf"\b(?P<top>[\w-]+)\s*/\s*{side}\b|\b{side}\s*/\s*(?P<bottom>[\w-]+)"
        rf"|\b(?P<short>(?-i:[A-Z]{{2,}}))\s+to\s+{side}\b",
        question,
        re.IGNORECASE,
    )
    return (found[0], found["top"] or found["bottom"] or found["short"]) if found else None


def means_ebit(question: str) -> bool:
    """Say whether it is about EBIT, which is not EBITDA."""
    words = _words(question)
    return "ebit" in words and "ebitda" not in words


def asks_for_advice(question: str) -> bool:
    """Say whether it is about what to do, or about what nobody knows yet."""
    return bool(_ADVICE.search(question))


def contains(question: str, words: str) -> bool:
    return bool(words.strip()) and words.casefold() in question.casefold()


def _pattern(name: str) -> re.Pattern[str]:
    return re.compile(rf"(?<!\w){re.escape(name)}(?:['’]?s)?(?!\w)", re.IGNORECASE)  # noqa: RUF001


def _words(text: str) -> set[str]:
    return set(re.findall(r"\w+", text.casefold()))
