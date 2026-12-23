"""What code reads in a question itself, so that it does not depend on the model.

The model chooses the steps. Which years and companies the question names is written there for
everyone to see, and a model that takes another year gives a right figure for a wrong question.
"""

import re
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Literal

from analyst import dates

_FULL = re.compile(  # not the amount in "HUF 2000 million"
    r"(?<![\d.,])(?<!HUF )(?<!EUR )(?<!USD )((?:19|20)\d\d)"
    r"(?!\d|[.,]\d|\s*(?:%|(?:percent|thousand|million|billion|mn|bn|HUF|EUR|USD)\b))",
    re.IGNORECASE,
)
_SECOND = re.compile(r"(?<!\d)(20)(\d\d)\s*([/–-])\s*(\d\d)(?![\d-])")  # 2024/25, 2024-25  # noqa: RUF001
_SHORT = re.compile(  # FY24, FY24/25, FY24-25
    r"\bFY\s?'?(\d\d)(?:\s*[/–-]\s*(\d\d))?(?!\d)",  # noqa: RUF001
    re.IGNORECASE,
)
_RANGE = re.compile(
    r"(\d{4})\s*(?:(?:(?:up )?to(?: and including)?|until|till|through|-|–)"  # noqa: RUF001
    r"|(?<=between \d{4} )and)\s*(?:FY\s?)?(\d{4})",
    re.IGNORECASE,
)
_LAST_YEARS = re.compile(
    r"\b(?:both|either|(?:last|past|latest|the|these)\s+(two|three|2|3)|(two|three)\s+latest)"
    r"\s+years?\b",
    re.IGNORECASE,
)
_EVERY_YEAR = re.compile(r"\b(?:each|every)\s+year\b|\ball\s+(?:the\s+)?years\b", re.IGNORECASE)
_PEOPLE = re.compile(
    r"\bhead ?count\b|\bstaff (?:size|numbers?|count)\b"
    r"|\b(?:number|size) of (?:the |its )?(?:staff|employees|people|workers|workforce)\b"
    r"|\bhow (?:many|large|big)\b.*\b(?:staff|employees|people|workers|workforce)\b"
    r"(?! (?:cost|exp))"
    r"|\b(?:per|for (?:every|each)) (?:employee|worker|person|head)\b",
    re.IGNORECASE,
)
_OPEN = re.compile(r"\b(?:since|from|after)\s+(?:FY\s?)?(\d{4})", re.IGNORECASE)
_ADVICE = re.compile(
    r"\b(?:should|buy|sell|invest|recommend|will|predict|forecast|today|tomorrow|now|next)\b",
    re.IGNORECASE,
)
_DIRECTION = re.compile(
    r"\b(?:(?<!add )(?<!adds )(?<!added )up|(?<!break )down|ris(?:e|en|ing)|rose"
    r"|fall(?:en|ing)?|fell|grow(?:n|ing|th)?|grew|drop(?:s|ped|ping)?|jump(?:s|ed)?"
    r"|shr[iau]nk(?:ing)?"
    r"|trend|(?:improv|increas|decreas|declin|deteriorat|worsen)\w*)\b",
    re.IGNORECASE,
)
_YES_OR_NO = re.compile(
    r"(?:^|[.?!,:;]\s*|\band\s+)(?:is|are|was|were|do|does|did|has|have|had|can|could)\b",
    re.IGNORECASE,
)
_OPEN_ANSWER = re.compile(r"\b(?:or|which|how|what|why|who|when|where)\b", re.IGNORECASE)
_AVERAGE = r"\b(?:average|avg|(?:the|a)\s+mean|median|cagr|compound)"
_NO_MEAN = re.compile(  # another kind of average, or one beside something else
    r"\b(?:median|cagr|weighted|grow\w*|chang\w+|increas\w+|decreas\w+|turnover|days|return on"
    r"|per(?!\s+(?:share|year|annum))|above|below|exceed\w*|compare\w*|versus|vs|than)\b",
    re.IGNORECASE,
)
_CURRENCIES = {
    "EUR": r"EUR|euros?|€",
    "USD": r"USD|(?:US |U\.S\. )?dollars?|US\$|\$",
    "HUF": r"HUF|forints?",
}
_SCALE = r"(?:thousands?|millions?|billions?|mn|bn|m)"
_OF_IT = r"(?:annual|yearly|growth|rate|of|for|the|its|value|level|[\w-]+['’]s|20\d\d)"  # noqa: RUF001
# What may follow a line, so that "average sales price" is not the average of the sales
_AFTER_IT = (
    r"(?!\s+(?!(?:of|for|on|over|in|from|between|since|during|across|per|and|or|at|was|were|is|are"
    r"|the|both|each|these|this|last|to|\d{4}|FY\s?\d+|did|does|has|have|by|generated|reported"
    r"|growth|balances?|positions?|levels?|figures?|(?-i:[A-Z]{2,}))\b)\w"
    r"|\s+to\s+(?!\d|FY)|\s+per\s+share)"
)
_NEXT_PART = re.compile(  # not the "and" in "2023 and 2024", "FY23 and FY24" or "and in 2024"
    r"[?;]|,?\s+and\s+(?!(?:(?:in|at|on|for|from|to|the|end|of|year(?:[\s-]end)?|financial|fiscal"
    r"|including|dec(?:ember)?)\s+)*(?:(?:FY|YE)\s?'?)?\d)",
    re.IGNORECASE,
)
_ALL_COMPANIES = re.compile(r"\b(?:both|each|two|all|companies)\b", re.IGNORECASE)
_OWNER = re.compile(r"((?:\bthe\s)?(?:[A-Z][\w&-]*\s)*[A-Z][\w&-]*)['’]s\b")  # noqa: RUF001
_NOT_AN_AMOUNT = re.compile(
    r"\b(?:why|explain\w*|reasons?|caus\w+|dr[io]ve\w*|because"
    r"|how (?:did|does|do|is|are|was|were|has|have)"
    r"|say\w*|said|describ\w*|comment\w*|discuss\w*|mention\w*|expect\w*|outlook|polic\w+|risks?"
    r"|strateg\w+|by \w+|per|split|break\w* ?down|broken|segments?|divisions?|consist\w*|includ\w+"
    r"|made up|mak(?:e|es|ing) up|what(?:['’]s| is| are| was| were)? in|who|whose|which|where|when"  # noqa: RUF001
    r"|will|next|future|propos\w+|plan(?:s|ned|ning)?|target\w*|aims?|goals?|guidance|forecast\w*"
    r"|valued|valuation|measured|recogni[sz]ed)\b|\bfor\s*\?*\s*$",
    re.IGNORECASE,
)
_HOW_MUCH = re.compile(
    r"\b(?:how (?:much|high|large|big)|total|sum|plus|minus|less|together|combined|share|costs?"
    r"|what (?:was|were|is|are|did|does))\b",
    re.IGNORECASE,
)
_CALCULATES = re.compile(
    r"\b(?:plus|minus|less|sum|total|together|combined?|both companies|add(?:s|ed|ing)?|subtract\w*"
    r"|differen\w+|differ|exceed\w*|share|percent\w*|per cent|proportion|fraction|part of|times"
    r"|multiple|ratio|per|for (?:every|each)|divided|after|before|without|excluding|net of|left"
    r"|remain\w*|how much (?:more|less|higher|lower|bigger|larger|smaller|greater))\b"
    r"|%|[^\W\d]\s*[/+−]\s*[^\W\d]|\s-\s",  # noqa: RUF001
    re.IGNORECASE,
)
_DIFFERENCE = re.compile(
    r"\b(?:minus|less|exceed\w*|subtract\w*|differen\w+|without|excluding|left|remain\w*"
    r"|(?:how much|by how much|what amount)\b.*\b(?:more|less|higher|lower|bigger|larger|smaller"
    r"|greater)|how much more)\b",
    re.IGNORECASE,
)
_SHARE = re.compile(
    r"\b(?:share|percent\w*|per cent|proportion|fraction|part of)\b|%", re.IGNORECASE
)
_MULTIPLE = re.compile(r"\b(?:times|multiple|ratio|how often|for every|per)\b", re.IGNORECASE)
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
    """Find 2024, FY24, 2024/25, 2024-25, "from 2023 to 2025", "since 2023" and dates."""
    text = dates.as_years(question)
    text = _SHORT.sub(lambda m: re.sub(r"\d\d", r"20\g<0>", m[0][2:]).replace("/", " "), text)
    text = _SECOND.sub(_in_full, text)
    named = [int(year) for year in _FULL.findall(text)]
    meant = set(named)
    for first, last in _RANGE.findall(text):
        meant |= set(range(int(first), int(last) + 1))
    if (start := _OPEN.search(text)) and int(start[1]) == max(named, default=0):
        meant |= set(range(int(start[1]), latest + 1))
    if not named and (last := _LAST_YEARS.search(text)):  # "both years"
        count = 3 if (last[1] or last[2] or "").casefold() in ("three", "3") else 2
        meant = set(range(latest - count + 1, latest + 1))
    return Years(tuple(dict.fromkeys(named)), frozenset(meant))


def _in_full(years: re.Match[str]) -> str:
    """Write 2024-25 as 2024-2025. A smaller second number is a month, as in 2024-12."""
    century, first, sign, second = years.groups()
    if sign != "/" and second <= first:
        return years[0]
    return f"{century}{first}{' ' if sign == '/' else '-'}{century}{second}"


def means_every_year(question: str) -> bool:
    return bool(_EVERY_YEAR.search(question))


def asks_for_people(question: str) -> bool:
    """Say whether it is about how many people a company has. A statement has only their costs."""
    return bool(_PEOPLE.search(question))


def names_a_period(question: str, period: str) -> bool:
    """Say whether words for a period, as the model quotes them, are in the question."""
    return bool((_words(period) - _NO_PERIOD) & _words(question))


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


def asks_for_an_amount(question: str) -> bool:
    """Say whether a line of the statements can answer it, and no reason or part of the line."""
    return not _NOT_AN_AMOUNT.search(question)


def asks_how_much(question: str) -> bool:
    """Say whether it wants an amount, which the statements may have."""
    return bool(_HOW_MUCH.search(question)) and asks_for_an_amount(question)


def asks_to_calculate(question: str) -> bool:
    """Say whether it has a word for adding, subtracting or dividing. A comparison has none."""
    return bool(_CALCULATES.search(question)) and not re.search(_AVERAGE, question, re.IGNORECASE)


def is_about_receiving(question: str) -> bool:
    return bool(re.search(r"\b(?:receiv\w+|got|get|gets|income|inflows?)\b", question, re.I))


def adds_years_up(question: str) -> bool:
    return bool(
        re.search(r"\b(?:together|combined|over|altogether|cumulat\w+|add\w*)\b", question, re.I)
    )


def asks_for_a_difference(question: str) -> bool:
    """Say whether something has to be taken away, so that a plain sum cannot be the answer."""
    return bool(_DIFFERENCE.search(question))


def share_or_multiple(question: str) -> Literal["percent", "times"] | None:
    """How the question wants the result of a division."""
    question = re.sub(r"\bshare capital\b", "", question, flags=re.IGNORECASE)
    if re.search(r"\bhow (?:many times|often)\b", question, re.IGNORECASE):
        return "times"
    if _SHARE.search(question):
        return "percent"
    return "times" if _MULTIPLE.search(question) else None


def asks_for_a_direction(question: str) -> bool:
    """Say whether it is about up or down, which needs two years."""
    return bool(_DIRECTION.search(question))


def is_yes_or_no(question: str) -> bool:
    """Say whether yes or no can be an answer. "Is A or B higher?" and "which" ask for a name."""
    return bool(_YES_OR_NO.search(question)) and not _OPEN_ANSWER.search(question)


def other_currency(question: str, own: str) -> bool:
    """Say whether it wants amounts in another currency than the one of the report."""
    return any(
        re.search(
            rf"\b(?:in|to|into)\s+(?:{_SCALE}\s+(?:of\s+)?)?(?:{signs})(?!\w)"
            rf"|\bhow many\s+(?:{_SCALE}\s+(?:of\s+)?)?(?:{signs})(?!\w)"
            # Not the amount of a question, such as "above 500 EUR"
            rf"|(?:(?<!\d\s)|(?<=\b20\d\d\s))(?<!\w)(?:(?:{signs})\s*{_SCALE}\b"
            rf"|(?!euro\b|(?:US |U\.S\. )?dollar\b)(?:{signs})\W*$)",  # not "a weaker dollar?"
            question,
            re.IGNORECASE,
        )
        for currency, signs in _CURRENCIES.items()
        if currency != own
    )


def asks_for_a_mean(question: str) -> bool:
    """Say whether an average is the sum divided by the number, and no median or growth rate."""
    return not _NO_MEAN.search(question)


def asks_for_an_average(question: str, names: Iterable[str], company: str = "") -> bool:
    """Say whether it is an average of this line."""
    line = rf"(?:{'|'.join(map(re.escape, names))})"
    owner = rf"(?:{re.escape(company)}\s+)?" if company else ""
    behind = rf"(?:\s+{re.escape(company)}\b)?" if company else ""
    before = rf"{_AVERAGE}\s+(?:{_OF_IT}\s+)*{owner}{line}\b{behind}{_AFTER_IT}"
    years = r"(?:(?:in|for|from|over)\s+)?(?:20\d\d(?:\s*(?:-|–|to|and)\s*20\d\d)?[\s,]*)?"  # noqa: RUF001
    after = (
        rf"{line}[\s,]*{years}(?:average|avg)\b(?!\s+(?!(?:of|for|over|in|\d{{4}}|FY\s?\d+)\b)\w)"
    )
    return bool(re.search(rf"{before}|{after}", question, re.IGNORECASE))


def years_to_average(question: str, latest: int) -> frozenset[int] | None:
    """The years of the average. Empty if none is named, None if the question has several periods.

    "Average revenue in 2023 and 2024, and revenue in 2025": code cannot always tell which years
    belong to the average, and an average over other years would look right.
    """
    found = {years(part, latest).meant for part in _NEXT_PART.split(question)} - {frozenset()}
    return None if len(found) > 1 else next(iter(found), frozenset())


def means_ebit(question: str) -> bool:
    """Say whether it is about EBIT, which is not EBITDA."""
    words = _words(question)
    return "ebit" in words and "ebitda" not in words


def asks_for_advice(question: str) -> bool:
    """Say whether it is about what to do, or about what nobody knows yet."""
    return bool(_ADVICE.search(question))


def contains(question: str, words: str) -> bool:
    return bool(words.strip()) and words.casefold() in question.casefold()


def is_told(name: str, question: str, texts: Iterable[str], latest: int) -> bool:
    """Say whether texts of the reports can answer for a name that no report is about.

    They can for a deal with another company or a plan for a later year. They do not hold the
    figure somebody asked for of another company, an earlier year or a quarter.
    """
    is_past = name.isdigit() and int(name) <= latest
    if is_past or name in dates.parts_of_a_year(question) or name in owners(question):
        return False
    return any(_pattern(name).search(text) for text in texts)


def _pattern(name: str) -> re.Pattern[str]:
    return re.compile(rf"(?<!\w){re.escape(name)}(?:['’]?s)?(?!\w)", re.IGNORECASE)  # noqa: RUF001


def _words(text: str) -> set[str]:
    return set(re.findall(r"\w+", text.casefold()))
