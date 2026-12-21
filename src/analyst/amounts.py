"""Numbers in a sentence, each with what belongs to it: currency, scale, sign and year."""

import re
from collections.abc import Sequence
from decimal import Decimal
from typing import NamedTuple

_CURRENCY = r"(?:HUF|EUR|USD|CZK|CNY|PLN|RON|RUB|GBP|CHF|forints?|euros?|dollars?|[€$£])"
_SCALE = r"(?:thousand|million|billion|trillion|mn\b|bn\b|th\b|m\b)"
_AMOUNT = re.compile(
    rf"(?P<minus>[-–]\s*)?(?P<before>{_CURRENCY})?\s*(?P<sign>[-–+])?(?P<open>\()?"  # noqa: RUF001
    r"(?<![\w.,])(?P<number>\d+(?:[.,]\d+)*)(?P<close>\))?"
    r"(?:\s*(?P<percent>%|per\s?cent\b|percentage points?\b)"
    rf"|\s*(?P<first>{_CURRENCY}(?!\s*[-–(]?\d))?\s*(?P<scale>{_SCALE})?"  # noqa: RUF001
    rf"\s*(?P<after>{_CURRENCY}(?!\s*[-–(]?\d))?)",  # noqa: RUF001
    re.IGNORECASE,
)
_CURRENCIES = {"€": "EUR", "euro": "EUR", "$": "USD", "dollar": "USD", "£": "GBP", "forint": "HUF"}
_SCALES = {
    "thousand": 3, "th": 3, "million": 6, "mn": 6, "m": 6, "billion": 9, "bn": 9, "trillion": 12,
}  # fmt: skip
YEAR = re.compile(r"(?<![\d.,])(?:19|20)\d\d\b(?![.,]\d{3})")
_MONTH = r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)"
_DAY = re.compile(
    rf"\b\d{{1,2}}(?:st|nd|rd|th)?(?=\s+(?:of\s+)?{_MONTH})|\b\d{{1,2}}(?=,\s+20\d\d)"
    r"|\b\d\d\.\d\d\.(?=\s?20\d\d)|(?<=20\d\d)\.\d\d\.\d\d\b"
    r"|(?<=\b[Ll]evel )\d|(?<=\bScope )\d|(?<=\bStage )\d|(?<=\bIFRS )\d+|(?<=\bIAS )\d+"
)
_YEAR_BEFORE = re.compile(
    r"\b(?:(?:a|one|the) year (?:earlier|before|ago)"
    r"|(?:the )?(?:previous|prior|preceding|last) year|previously|before(?=[.,;]|$))\b",
    re.IGNORECASE,
)
_NEXT_THOUGHT = re.compile(
    r"\b(?:below|above|from(?=\W*(?:HUF|EUR|USD)?\W*\d)|compared|than|versus|against|while|and|but|after)\b"
)


_ABOUT = re.compile(
    r"\b(?:about|around|approximately|roughly|nearly|almost)\W*(?:HUF|EUR|USD)?\W*$", re.IGNORECASE
)


_BASE = (
    r"\b(?:compared (?:to|with)|than|from|against|versus|on|over|after|below|above|relative to)\W*"
    r"(?:(?:in|the|at|end|of|level|that|FY|year-end|figure|for)\W+){0,5}(?:the \w+ of )?"
)
_COMPARED = re.compile(r"\b(?:compared (?:to|with)|than(?: in)?|versus)\W*(?:FY)?\W*$")


_COUNTED = re.compile(r"\s*(?:barrels|bbl|tonnes|tons|cubic|boe|customers|people|vehicles)")


class Amount(NamedTuple):
    number: Decimal
    currency: str  # such as "HUF", or empty
    scale: int | None  # 6 for millions
    percent: bool
    negative: bool
    start: int  # of the digits
    end: int  # with the unit
    digits: str  # as they are written
    is_count: bool  # of something, such as tonnes or people, not an amount of money


def number_of(digits: str) -> Decimal | None:
    """Without separators. A date such as 31.12.2025 is no number."""
    if re.fullmatch(r"\d+,\d{1,2}", digits):  # "74,8" in a text translated from Hungarian
        digits = digits.replace(",", ".")
    digits = digits.replace(",", "")
    return Decimal(digits) if digits.count(".") < 2 else None


def scale_of(word: str) -> int:
    return _SCALES[word.casefold()]


def currency_of(word: str) -> str:
    word = word.casefold().removesuffix("s")
    return _CURRENCIES.get(word, word.upper())


def amounts(text: str) -> list[Amount]:
    """Every number of a text that is neither a year nor the day of a date."""
    days = [found.span() for found in _DAY.finditer(text)]
    found: list[Amount] = []
    for one in _AMOUNT.finditer(text):
        start, end = one.span("number")
        unit = one["before"] or one["first"] or one["after"] or ""
        number = number_of(one["number"])
        is_year = YEAR.fullmatch(one["number"]) and not (unit or one["scale"] or one["percent"])
        if number is None or is_year or any(a < end and start < b for a, b in days):
            continue
        signs = (one["minus"] or "") + (one["sign"] or "")
        if re.search(r"\d\s*$", text[: one.start()]):
            signs = ""  # "70-90" is a range
        found.append(
            Amount(
                number=number,
                currency=currency_of(unit) if unit else "",
                scale=scale_of(one["scale"]) if one["scale"] else None,
                percent=bool(one["percent"]),
                negative=bool(one["open"] and one["close"]) or "-" in signs or "–" in signs,  # noqa: RUF001
                start=start,
                end=one.end(),
                digits=one["number"],
                is_count=not unit and bool(_COUNTED.match(text, one.end())),
            )
        )
    return found


def is_same(claimed: Amount, printed: Amount) -> bool:
    """The same amount, also in another scale and rounded to the digits that are given."""
    if claimed.percent != printed.percent:
        return False
    if claimed.currency and printed.currency and claimed.currency != printed.currency:
        return False
    one, other = (a.scale if a.scale is not None else 0 if a.currency else None
                  for a in (claimed, printed))  # fmt: skip
    if one is None or other is None or one == other or claimed.number == printed.number < 1000:
        fits = is_near(claimed.number, printed.number)
        return fits and (one is None or other in (None, one))
    return is_rounded(claimed.number, printed.number.scaleb(other - one))


def is_rounded(short: Decimal, long: Decimal) -> bool:
    return round(long, max(0, -int(short.as_tuple().exponent))) == short


def is_near(short: Decimal, long: Decimal) -> bool:
    """The same, or rounded to three digits or more: 20.6 for 20.58."""
    return short == long or (len(short.as_tuple().digits) >= 3 and is_rounded(short, long))


def is_about(text: str, claimed: Amount, printed: Amount) -> bool:
    """ "About 24%" for 23.98%."""
    fits = claimed[1:4] == printed[1:4]  # currency, scale, percent
    return (
        bool(_ABOUT.search(text[: claimed.start]))
        and fits
        and is_rounded(claimed.number, printed.number)
    )


def with_years(text: str, year: int) -> str:
    """ "A year earlier" as a number, in a report for this year."""
    return _YEAR_BEFORE.sub(str(year - 1), text)


def is_start(text: str, amount: Amount) -> bool:
    """The first number in "from 4 to 5"."""
    return bool(re.search(r"\bfrom\W*(?:HUF|EUR|USD)?\W*$", text[: amount.start]))


def is_compared(text: str, year: int) -> bool:
    """The year is only what another one is compared with: "17% less than in 2024"."""
    return bool(re.search(rf"{_BASE}{year}\b", text, re.IGNORECASE))


def year_of(text: str, amount: Amount, others: Sequence[Amount]) -> int | None:
    """The year of an amount, as in "5 in 2025, compared to 4 in 2024"."""
    before = max((one.end for one in others if one.end <= amount.start), default=0)
    after = min((one.start for one in others if one.start >= amount.end), default=len(text))
    bracket = re.search(r"\(([^()]*)$", text[: amount.start])
    if bracket and (inside := YEAR.findall(bracket[1])):  # "(31 December 2024: HUF 4 million)"
        return int(inside[-1])
    end = amount.end
    if again := re.match(r"\s*\([^():]*\)", text[end:]):  # "HUF 5 bn (USD 2 mn) in 2025"
        end += again.end()
        after = min((one.start for one in others if one.start >= end), default=len(text))
    behind = re.sub(r"\([^)]*:[^)]*$", "", text[end:after]).partition(";")[0]
    year = YEAR.search(behind)
    if year and not _NEXT_THOUGHT.search(behind[: year.start()]):
        return int(year[0])
    if is_start(text, amount):  # in "from 4 to 5 in 2025", the 4 has no year of its own
        return None
    in_front = [
        int(year[0])
        for year in YEAR.finditer(text, before, amount.start)
        if not _COMPARED.search(text[: year.start()])
    ]
    return in_front[-1] if in_front else None
