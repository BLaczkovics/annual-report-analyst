"""Dates and parts of a year in a question. The statements hold full years and their last day only.

Without this, "revenue in nine months of 2025" gets the revenue of the whole year.
"""

import re

_MONTHS = (
    *("January", "February", "March", "April", "May", "June"),
    *("July", "August", "September", "October", "November", "December"),
)
_MONTH = (  # without December, whose end is the end of the year
    r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?"
    r"|sept?(?:ember)?|oct(?:ober)?|nov(?:ember)?)\b\.?"
)
_YEAR = r"(?:['’]?\d\d|(?:19|20)\d\d)(?!\d)"  # noqa: RUF001
_DAY = r"\d{1,2}(?:st|nd|rd|th)?"
_DAY_FIRST = re.compile(r"(?<![\d.,])(\d{1,2})([./-])\s?(\d{1,2})\2\s?((?:19|20)\d\d)(?![\d])\.?")
_YEAR_FIRST = re.compile(r"(?<![\d.,])((?:19|20)\d\d)([./-])\s?(\d{1,2})\2\s?(\d{1,2})(?!\d)\.?")
_YEAR_END = re.compile(r"\b(?:YE\s?|Dec(?:ember)?[-\s]?(?=['’])|Dec-)['’]?(\d\d)(?!\d)", re.I)  # noqa: RUF001
_TO_A_DATE = re.compile(
    rf"(?<=\d)\s*[-–]\s*(?=\d{{1,2}} (?:{'|'.join(_MONTHS)}) \d{{4}})"  # noqa: RUF001
)
_LIST = re.compile(r"\b((?:19|20)\d\d),(?=(?:19|20)\d\d\b)")
_TO = r"\s*(?:to|until|till|through|and|-|–)\s*"  # noqa: RUF001
_WHOLE_YEAR = re.compile(
    rf"\b(?:1(?:st)?\s+)?jan(?:uary)?(?:\s+1(?:st)?\b,?)?(?:\s+20\d\d)?{_TO}"
    r"(?:the\s+)?(?:end\s+of\s+)?(?:31(?:st)?\s+)?dec(?:ember)?\b"
    rf"|\b(?:the\s+)?(?:beginning|start)(?:\s+of\s+[\w ]{{2,20}}?)?{_TO}(?:the\s+)?end\b"
    r"|\bsince\s+(?:the\s+)?(?:beginning|start)\s+of\b"
    r"|\bsince\s+(?:1(?:st)?\s+)?jan(?:uary)?\b(?:\s+1(?:st)?\b,?)?",
    re.IGNORECASE,
)
_COUNT = r"(?:[1-9]|1[01]|one|two|three|four|five|six|seven|eight|nine|ten|eleven)"
_PART = re.compile(
    r"(?<![a-z])(?:Q[1-4]|[1-4]Q|H[12]|[1-4]H|half[- ]year|(?:first|second) half"
    # "A quarter of the assets" is a share, "a quarter of 2025" is a part of a year.
    r"|quarter(?:ly|(?! of)|(?<!\ba quarter)(?<!\bone quarter)"
    r"|(?= of (?:the )?(?:financial |fiscal )?(?:year|FY|20\d\d)))"
    rf"|(?:first|last|past|latest|final)\s+{_COUNT}\s+months"
    # "Due within six months" is about a payment, not about a period of the statements.
    rf"|{_COUNT}[- ]months?(?=\s+(?:of|to|ended|ending|until|figures?|results?|revenue|20\d\d))"
    r"|(?<!HUF )(?<!EUR )(?<!USD )[369]M(?!\s*(?:HUF|EUR|USD))"
    r"|year[- ]to[- ]date|YTD|monthly|mid[- ]?(?:year|20\d\d)"
    r"|(?:beginning|start) of (?:the )?(?:financial |fiscal )?(?:year|FY\s?\d\d|20\d\d)"
    r"|opening (?:balances?|cash|debt|net debt|equity|(?:total )?assets))(?![a-z])",
    re.IGNORECASE,
)
_IN_A_MONTH = re.compile(
    rf"(?<![\w-])(?:(?:{_DAY}\s+(?:of\s+)?)?{_MONTH}(?:\s+{_DAY}(?!\d),?)?[\s-]?(?:of\s+)?{_YEAR}"
    rf"|{_DAY}\s+(?:of\s+)?{_MONTH}(?!\s+(?:be|have|not)\b)"
    rf"|(?:(?<=\bin )|(?<=\bof )|(?<=\bby )|(?<=\bfor )|(?<=\bend )|(?<=\buntil )|(?<=\bduring ))"
    rf"{_MONTH}"
    r"|(?:[1-9]|[12]\d|30)(?:st|nd|rd|th)?\s+(?:of\s+)?dec(?:ember)?\b(?:\s+20\d\d)?)",
    re.IGNORECASE,
)
_IN_DECEMBER = re.compile(
    r"\b(?:in|during|for|month of)\s+(dec(?:ember)?\b(?!\s+31)(?:\s+20\d\d)?)", re.IGNORECASE
)
_ON_A_DAY = re.compile(  # lines of the balance sheet, which stand at the end of the year
    r"\b(?:cash|debt|assets?|liabilit\w+|equity|loans?|borrowings?|inventor\w+|receivables?"
    r"|payables?|provisions?|leverage|gearing)\b(?! flow)",
    re.IGNORECASE,
)
_WHY = re.compile(  # a month in such a question can be the time of an event
    r"\b(?:why|reasons?|explain\w*|caus\w+|dr[io]ve\w*|because|after|following|effect|impact)\b",
    re.IGNORECASE,
)


def in_words(question: str) -> str:
    """Write 31.12.2024, 2024-12-31 and 12/31/2024 as 31 December 2024, and YE24 as 2024."""
    text = _DAY_FIRST.sub(lambda m: _date(int(m[1]), int(m[3]), m[4]) or m[0], question)
    text = _YEAR_FIRST.sub(lambda m: _date(int(m[4]), int(m[3]), m[1]) or m[0], text)
    text = _TO_A_DATE.sub(" to ", text)  # "2024 - 31" would be read as 2024 to 2031
    text = _YEAR_END.sub(r"December 20\1", text)
    return _LIST.sub(r"\1, ", text)


def _date(day: int, month: int, year: str) -> str:
    if month > 12:  # the American order
        day, month = month, day
    return f"{day} {_MONTHS[month - 1]} {year}" if 1 <= month <= 12 and 1 <= day <= 31 else ""


def parts_of_a_year(question: str) -> list[str]:
    """Find quarters, months, days within a year and its beginning, in the words of the question."""
    text = _WHOLE_YEAR.sub(" ", in_words(question))
    found = [match[0] for match in _PART.finditer(text)]
    if not _WHY.search(text):
        found += [match[0].strip() for match in _IN_A_MONTH.finditer(text)]
        if not _ON_A_DAY.search(text):
            found += [match[1] for match in _IN_DECEMBER.finditer(text)]
    return found
