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
_THE_YEAR = r"(?:the )?(?:financial |fiscal )?(?:year|period|FY\s?\d\d|20\d\d)"
_DAY = r"\d{1,2}(?:st|nd|rd|th)?"
_NOT_THE_LAST = r"(?:[1-9]|[12]\d|30)(?:st|nd|rd|th)?"  # days of December
_TO = r"\s*(?:(?:up\s+)?to|until|till|through|and|-|–)\s*"  # noqa: RUF001

# How dates are written
_DAY_FIRST = re.compile(r"(?<![\d.,])(\d{1,2})([./-])\s?(\d{1,2})\2\s?((?:19|20)?\d\d)(?!\d)\.?")
_YEAR_FIRST = re.compile(r"(?<![\d.,])((?:19|20)\d\d)([./-])\s?(\d{1,2})\2\s?(\d{1,2})(?!\d)\.?")
_WITH_HYPHENS = re.compile(r"\b(\d{1,2})-([A-Za-z]{3,9})-(?:20)?(\d\d)\b")
_TO_A_DATE = re.compile(
    rf"(?<=\d)\s*[-–]\s*(?=\d{{1,2}} (?:{'|'.join(_MONTHS)}) \d{{4}})"  # noqa: RUF001
)
_YEAR_END = re.compile(  # not "Dec-31"
    r"\b(?:YE\s?|Dec(?:ember)?[-\s]?(?=['’])|Dec-)['’]?([0-2]\d)(?!\d)"  # noqa: RUF001
    r"|\bDec(?:ember)?\s(2[2-9])(?!\d|st|nd|rd|th|,?\s*20\d\d)",
    re.IGNORECASE,
)
_LAST_MONTH = re.compile(r"(?<![\d./-])(202\d)/12(?![\d/])")  # 2011/12 is a financial year
_LIST = re.compile(r"\b((?:19|20)\d\d),(?=(?:19|20)\d\d\b)")
_LAST_DAY = re.compile(
    r"\b(?:the\s+)?(?:end\s+of\s+)?(?:31(?:st)?\s+(?:of\s+)?)?dec(?:ember)?\s+(?:31(?:st)?,?\s+)?"
    r"(?=20\d\d)|\b(?:the\s+)?end\s+of\s+(?=20\d\d)",
    re.IGNORECASE,
)
_FIRST_DAY = re.compile(
    r"\b(since|from|between)\s+(?:(?:the\s+)?(?:beginning|start)\s+of\s+"
    r"|(?:0?1(?:st)?\s+)?jan(?:uary)?\s+(?:1(?:st)?,?\s+)?)(20\d\d)",
    re.IGNORECASE,
)

# Periods that are a whole year, or run from its beginning
_WHOLE_YEAR = re.compile(
    rf"\b(?:0?1(?:st)?\s+)?jan(?:uary)?(?:\s+1(?:st)?\b,?)?(?:\s+20\d\d)?{_TO}"
    r"(?:(?:the\s+)?(?:end\s+of\s+)?(?:31(?:st)?\s+)?dec(?:ember)?\b"
    r"|(?:the\s+)?end\s+of\s+(?:the\s+(?:financial\s+|fiscal\s+)?year|20\d\d)\b)"
    rf"|\b(?:the\s+)?(?:beginning|start)(?:\s+of\s+[\w ]{{2,20}}?)?{_TO}(?:the\s+)?end\b"
    r"|\b(?:since|from)\s+(?:the\s+)?(?:beginning|start)\s+of\b"
    r"|\bsince\s+(?:0?1(?:st)?\s+)?jan(?:uary)?\b(?:\s+1(?:st)?\b,?)?"
    # Without the word before it, or "the half year beginning 1 January" would lose its "half year"
    r"|(?<=\byear )(?:starting|beginning|commencing)\s+(?:on\s+|in\s+)?(?:0?1(?:st)?\s+)?"
    r"jan(?:uary)?\b(?:\s+1(?:st)?\b,?)?(?:\s+20\d\d)?",
    re.IGNORECASE,
)
_CLOSING = re.compile(r"\b(?:end|closing|year[- ]end)\b", re.IGNORECASE)
_OPENING = re.compile(
    rf"\bopening\b|\b(?:beginning|start) of {_THE_YEAR}\b",
    re.IGNORECASE,
)

_COUNT = r"(?<![\d.,])(?:[1-9]|1[01]|one|two|three|four|five|six|seven|eight|nine|ten|eleven)"
_RESULT = (
    r"(?:revenues?|sales|(?:net |operating )?(?:profit|income|loss|results?)|EBIT(?:DA)?|earnings)"
)
_PART = re.compile(
    r"(?<![a-z])(?:Q[1-4]|[1-4]Q|H[12]|[1-4]H|HY\s?\d\d|half[- ]year(?:ly)?|semi[- ]?annual"
    r"|(?:first|second) half|(?:first|last)\s+(?:two|three|2|3)\s+quarters"
    # "A quarter of the assets" is a share, "a quarter of 2025" is a part of a year.
    r"|quarter(?:ly|(?! of)|(?<!\ba quarter)(?<!\bone quarter)"
    r"|(?= of (?:the )?(?:financial |fiscal )?(?:year|FY|20\d\d)))"
    rf"|(?:first|last|past|latest|final)\s+{_COUNT}\s+months"
    # "Due within six months of the date" is about a payment, not about a period.
    rf"|{_COUNT}[- ](?:months?|mths?|mo\b\.?)(?=\s+(?:of {_THE_YEAR}"
    rf"|(?:to|until)(?!\s+(?:maturity|run))|ended|ending|period|figures?|cash|{_RESULT}|20\d\d))"
    r"|(?<!HUF )(?<!EUR )(?<!USD )(?<![\d.,€$])[369]M"
    r"(?!\s*(?:HUF|EUR|USD|forints?|euros?|dollars?))"
    rf"|year[- ]to[- ]date|YTD|monthly|(?:weekly|daily|interim) {_RESULT}"
    r"|(?:spring|summer|autumn|winter)(?: months)?(?: of)? 20\d\d|(?:per|by|each|every) month"
    r"|(?:mid|early|late|(?:in the )?middle of)[- ]?(?:the )?(?:year|20\d\d)"
    rf"|(?:{'|'.join(m for m in _MONTHS if m != 'May')})(?: 20\d\d)? {_RESULT}"
    r"|(?<!\d)20\d\d[-/.](?:0[1-9]|1[01])(?![\d./-])"
    r"|(?<![\d./-])(?:0?[1-9]|1[01])/20\d\d"
    rf"|(?:beginning|start) of {_THE_YEAR}"
    r"|opening (?:balances?|cash|debt|net debt|equity|(?:total )?assets))(?![a-z])",
    re.IGNORECASE,
)
_IN_A_MONTH = re.compile(
    rf"(?<!\w)(?:(?:{_DAY}\s+(?:of\s+)?)?{_MONTH}(?:\s+{_DAY}(?!\d),?)?[\s-]?(?:of\s+)?{_YEAR}"
    rf"|{_DAY}\s+(?:of\s+)?{_MONTH}(?!\s+(?:be|have|not)\b)"
    r"|(?:(?<=\bin )|(?<=\bto )|(?<=\bof )|(?<=\bby )|(?<=\bfor )|(?<=\bend )|(?<=\buntil )"
    rf"|(?<=\bduring )){_MONTH}"
    rf"|{_NOT_THE_LAST}\s+(?:of\s+)?dec(?:ember)?\b(?:\s+20\d\d)?"
    rf"|dec(?:ember)?\s+{_NOT_THE_LAST},?\s+20\d\d)",
    re.IGNORECASE,
)
_ON_A_DATE = re.compile(  # whatever happened before it
    rf"\b(?:at|on|as of)\s+({_DAY}\s+(?:of\s+)?{_MONTH}\s+20\d\d)", re.IGNORECASE
)
_YEAR_THEN_MONTH = re.compile(rf"\b20\d\d\s+{_MONTH}(?!\s+(?:be|have|not)\b)", re.IGNORECASE)
_WHOLE = re.compile(r"\b(?:year|twelve|12)\b", re.IGNORECASE)
_IN_DECEMBER = re.compile(
    r"\b(?:in|during|for|month of)\s+(dec(?:ember)?\b(?!\s+31)(?:\s+20\d\d)?)", re.IGNORECASE
)
_ON_A_DAY = re.compile(  # lines of the balance sheet, which stand at the end of the year
    r"\b(?:cash|debt|assets?|liabilit\w+|equity|loans?|borrowings?|inventor\w+|receivables?"
    r"|payables?|provisions?|leverage|gearing)\b(?! flow)",
    re.IGNORECASE,
)
_MOVED = re.compile(r"\b(?:generat\w+|repa[iy]\w*|spen[dt]\w*|return on)\b", re.IGNORECASE)
_FLOWS = re.compile(  # in the course of a year, whatever else the question names
    rf"{_MOVED.pattern}|\b(?:capex|capital expenditures?|depreciation|dividends?|cash flows?)\b",
    re.IGNORECASE,
)
_BALANCE = r"(?:cash|debt|(?:fixed |total )?assets|liabilities|equity|borrowings|loans|inventories)"
_CHANGE = (
    r"(?:chang|develop|evolv|mov|ris|rose|grow|grew|increas|fall|fell|declin|decreas|drop|reduc)\w*"
)
_BALANCE_CHANGES = re.compile(  # then it begins with the year before, whatever flow is named too
    rf"(?<!\bon )(?<!\bof )(?<!fixed )\b{_BALANCE}\s+(?:position\s+)?{_CHANGE}"
    rf"|\b{_CHANGE}\s+(?:in|of)\s+(?:[\w'’]+\s+){{0,3}}?{_BALANCE}\b(?! flow)",  # noqa: RUF001
    re.IGNORECASE,
)
_WHY = re.compile(r"\b(?:why|reasons?|explain\w*|dr[io]ve\w*)\b", re.IGNORECASE)
_AMOUNT_IN_A_MONTH = re.compile(  # an event does not change which month is asked for
    rf"\b(?:{_RESULT}|cash|debt|equity|assets|capex)\s+(?:in|for|during)\s+"
    rf"((?:{_DAY}\s+(?:of\s+)?)?{_MONTH}(?:\s+(?:of\s+)?{_YEAR})?)"
    # "The sale of assets in June 2025 affected ..." is the event itself
    rf"(?!(?:\s+(?:of\s+)?{_YEAR})?\s+(?:(?:ha[sd]|have)\s+)?(?:affect\w*|on\s+(?!\d)))",
    re.IGNORECASE,
)
_EVENT = re.compile(  # a month in such a question can be the time of an event
    r"\b(?:why|reasons?|explain\w*|caus\w+|dr[io]ve\w*|because|effect|impact|affect\w*|despite"
    r"|following|publish\w*|approv\w+|announc\w+|releas\w+|decision|due|matur\w+"
    r"|after(?!\s+(?:tax|taxes|interest|minorit\w+|dividends?|the end|\d)\b))\b",
    re.IGNORECASE,
)


def in_words(question: str) -> str:
    """Write 31.12.2024, 2024-12-31 and 12/31/2024 as 31 December 2024, and YE24 as 2024."""
    text = _DAY_FIRST.sub(lambda m: _date(int(m[1]), int(m[3]), m[4]) or m[0], question)
    text = _YEAR_FIRST.sub(lambda m: _date(int(m[4]), int(m[3]), m[1]) or m[0], text)
    text = _WITH_HYPHENS.sub(r"\1 \2 20\3", text)
    text = _LAST_MONTH.sub(r"December \1", text)
    text = _TO_A_DATE.sub(" to ", text)  # "2024 - 31" would be read as 2024 to 2031
    text = _YEAR_END.sub(lambda m: f"December 20{m[1] or m[2]}", text)
    return _LIST.sub(r"\1, ", text)


def _date(day: int, month: int, year: str) -> str:
    if month > 12:  # the American order
        day, month = month, day
    if not (1 <= month <= 12 and 1 <= day <= 31):
        return ""
    return f"{day} {_MONTHS[month - 1]} {year if len(year) == 4 else f'20{year}'}"


def as_years(question: str) -> str:
    """Leave only the year of its last day. For a balance, a year begins where the last one ended.

    So the change of cash since January 2024 begins with the figure of 2023.
    """
    text = in_words(question)
    is_balance = _BALANCE_CHANGES.search(text) or not _FLOWS.search(text)
    before = 1 if _ON_A_DAY.search(text) and is_balance else 0
    text = _FIRST_DAY.sub(lambda m: f"{m[1]} {int(m[2]) - before}", text)
    return _LAST_DAY.sub("", text)


def parts_of_a_year(question: str) -> list[str]:
    """Find quarters, months, days within a year and its beginning, in the words of the question."""
    text = _WHOLE_YEAR.sub(" ", in_words(question))
    if _CLOSING.search(text):  # the end of a year beside its beginning: two figures it has
        text = _OPENING.sub(" ", text)
    found = [match[0] for match in _PART.finditer(text)]
    if _EVENT.search(text):
        if not _WHY.search(text):
            found += [
                match[1]
                for match in _AMOUNT_IN_A_MONTH.finditer(text)
                # Beside a year of its own, the month can be the time of the event
                if not re.search(r"\b20\d\d\b", text[: match.start(1)] + text[match.end(1) :])
            ]
        found += [match[1] for match in _ON_A_DATE.finditer(text) if match[1] not in found]
    else:
        found += [match[0].strip() for match in _IN_A_MONTH.finditer(text)]
        if not found:
            found += [match[0].strip() for match in _YEAR_THEN_MONTH.finditer(text)]
        is_a_day = _ON_A_DAY.search(text) and not _MOVED.search(text)
        if not is_a_day and not _WHOLE.search(text):
            found += [match[1] for match in _IN_DECEMBER.finditer(text)]
    return found


def months_beside_an_event(question: str) -> list[str]:
    """Months that may be the time of an event or the period asked for. Code cannot tell which."""
    text = _WHOLE_YEAR.sub(" ", in_words(question))
    if not _EVENT.search(text):
        return []
    known = parts_of_a_year(question)
    found = dict.fromkeys(match[0].strip() for match in _IN_A_MONTH.finditer(text))
    return [month for month in found if month not in known]
