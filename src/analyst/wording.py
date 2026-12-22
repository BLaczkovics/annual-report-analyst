"""Words that change what a sentence says: directions, causes, limits, calculations, negations."""

import re

_UP = (
    r"(?:(?<!used )(?<!made )(?<!make )up(?! to\b)|ris(?:e|es|en|ing)|rose|grow(?:n|ing|th|s)?|grew"
    r"|higher|more|climb\w*|increas\w*|jump\w*|surg\w*|strengthen\w*|appreciat\w*|widen\w*|above)"
)
_DOWN = (
    r"(?:(?<!wrote )(?<!written )down|slow\w*|fall(?:s|en|ing)?|fell|lower\w*|less|drop\w*"
    r"|reduc\w*|decreas\w*|declin\w*|shr[aiu]nk\w*|contract(?:ed|ion)|weaken\w*|narrow\w*|slip\w*|below)"
)
MOVE = re.compile(rf"\b(?:(?P<up>{_UP})|(?P<down>{_DOWN}))\b", re.IGNORECASE)
_BETTER = r"(?:better|improv\w*)"
_WORSE = r"(?:wors\w*|deteriorat\w*)"
QUALITY = re.compile(rf"\b(?:(?P<better>{_BETTER})|(?P<worse>{_WORSE}))\b", re.IGNORECASE)
STEADY = re.compile(r"\b(?:stable|unchanged|flat|constant)\b", re.IGNORECASE)
CHANGED = rf"(?:{_UP}|{_DOWN}|{_BETTER}|{_WORSE}|sav\w*|chang\w*|differ\w*)"

# After these words, a negative number may be given without its minus.
MINUS = re.compile(
    r"\b(?:loss(?:es)?|lost|negative|minus|deficit|outflows?|expens\w+|costs?|charges?|paid|pay|spen[dt]\w*"
    r"|payments?|used|purchas\w*|acqui\w*|impair\w*|deduct\w*|writ\w+|repa(?:id|y\w*)|liabilit\w*"
    r"|invest(?:ed|ing|ments?)|capex|expenditures?|amorti\w*|depreciat\w*|derecogni\w*|disposals?"
    r"|provisions?|offset\w*|eliminat\w*|contra\w*|unfavou?rabl\w*)\b"
    rf"|\b{_DOWN}\b|[(–-]\s?\d",  # noqa: RUF001
    re.IGNORECASE,
)
LOSS = re.compile(r"\b(?:loss(?:es)?|lost|negative|deficit|minus)\b", re.IGNORECASE)
PROFIT = re.compile(r"\b(?:profits?|gains?|income|earned)\b", re.IGNORECASE)

CAUSE = re.compile(
    r"\b(?:due to|because(?: of)?|owing to|driven by|as a (?:result|consequence) of"
    r"|result(?:ed|ing|s)? (?:from|in)|thanks to|caused(?: by)?|lead(?:s|ing)? to|led to"
    r"|contribut\w+ to|attributable to|on account of|explained by|triggered by|stemm\w+ from"
    r"|supported by|which is why|therefore|reasons? (?:for|behind|was|is|why))\b"
    r"|, as (?:it|they|the|this|there|its)\b",
    re.IGNORECASE,
)
CAUSE_IN_QUOTE = re.compile(
    rf"{CAUSE.pattern}|\b(?:due|owing|reasons?|because|caus\w+|driv\w+|result\w*|led|lead\w*"
    r"|contribut\w+|consequen\w+|effects?|affect\w*|influenc\w*|impact\w*|so that|attribut\w+|since"
    r"|following|thanks|support\w*|mitigat\w*|offset\w*|thereby|in view of|given|burden\w*|unlike"
    r"|precaution|as (?:it|they|the|this|there|its))\b",
    re.IGNORECASE,
)
SUM = re.compile(
    r"\b(?:plus|minus|sum of|combined|added together|in total|altogether|on average|averag\w*|twice"
    r"|double[sd]?|half|halved|tripled?|times (?:higher|as|more)|net of|difference between"
    r"|a (?:third|quarter) of)\b",
    re.IGNORECASE,
)
_LIMITS = re.compile(
    r"\b(?:(?P<most>below|under|nearly|almost|(?:less|lower) than|at most|up to|maximum|max\.?"
    r"|within"
    r"|(?:not|no) (?:be )?(?:more|higher|greater) than|not (?:to )?exceed\w*|cannot exceed"
    r"|upper limit|not above)"
    r"|(?P<least>above|over|(?:more|higher|greater) than|at least|minimum|min\.?|exceed\w*"
    r"|(?:not|no) (?:be )?(?:less|lower) than|lower limit|not (?:fall )?below))\b"
    r"|(?P<sign>[<>≤≥])",
    re.IGNORECASE,
)
EXPLICIT_LIMITS = (
    re.compile(r"\b(?:at most|maximum|upper limit|no more than|not exceed\w*|up to)\b", re.I),
    re.compile(r"\b(?:at least|minimum|lower limit|(?:no|not) less than)\b", re.IGNORECASE),
)
NOT = re.compile(r"\b(?:not|no(?!\.)|never|without|none|nor|neither|cannot)\b|n['’]t\b", re.I)  # noqa: RUF001
_RANGE = re.compile(
    r"\b(?:range[sd]? (?:of|from|between)|between)\s+(?P<least>\d[\d.,]*)\s*%?\s*(?:and|to|[-–])"  # noqa: RUF001
    r"\s*(?P<most>\d[\d.,]*)",
    re.IGNORECASE,
)
MONTH = re.compile(
    r"\b(?:January|February|March|April|May|June|July|August|September|October|November|December)\b"
)
YEAR_END = re.compile(r"\b(?:31(?:st)?(?: of)?|(?:the )?end of) December\b", re.IGNORECASE)
_LIMIT_WITH_NOT = re.compile(
    r"\b(?:not|no|cannot)\s+(?:to |be |fall |have )*(?:more|less|fewer|higher|lower|greater|later"
    r"|earlier|exceed\w*|above|below)\b",
    re.IGNORECASE,
)
NEGATED = re.compile(r"\b(?:not|never|cannot)\s+(?:\w{1,4}\s+){0,2}?(\w{4,})", re.IGNORECASE)

# With these words, the model explained a quote instead of repeating it.
MEANING = re.compile(
    r"\b(?:indicat(?!ors?\b)|suggest|impl(?:y|ies)|demonstrat|highlight|reflect|signal)\w*"
    r"|\bwhich (?:is (?:related|part)|means|shows)\b",
    re.IGNORECASE,
)
SUPERLATIVE = re.compile(
    r"\b(?:largest|biggest|highest|lowest|smallest|greatest|best|worst|strongest|only|sole|record"
    r"|most (?:of|important|significant)|first|leading(?! to\b))\b",
    re.IGNORECASE,
)
SAME_SUPERLATIVE = (
    ("largest", "biggest", "highest", "greatest", "most", "main", "major", "primar", "significant",
     "number one"),
    ("only", "sole", "exclusiv"), ("first", "initial"), ("lowest", "smallest"),
    ("best", "strongest"),
)  # fmt: skip
NUMBER_WORDS = {
    "two": "2|twice|both|double", "three": "3", "four": "4", "five": "5", "six": "6",
    "seven": "7", "eight": "8", "nine": "9", "ten": "10", "twelve": "12",
}  # fmt: skip

_EMPTY = frozenset(
    re.findall(
        r"\w+",
        """the and for its that with from which was were has have had are this than into been their
        also not year years company group total amount amounted million billion huf eur usd
        reported compared report end other such while during due including included includes
        forint forints euro euros dollar dollars""",
    )
)


_SAME = {
    stem: words[0][:5]
    for words in (
        ("payment", "paid", "pay", "pays"), ("cost", "spent", "spend", "expen"),
        ("sales", "sale", "sold", "sell"), ("purchase", "bough", "buyin", "acqui"),
        ("growth", "grew", "grow", "grown"), ("rise", "rose", "risen", "ris"),
    )
    for stem in words
}  # fmt: skip


def stems(text: str) -> set[str]:
    """The words that carry meaning, without their endings: "increased" is "increases"."""
    text = re.sub(r"['’]s\b", "", text).casefold()  # noqa: RUF001
    words = (word for word in re.findall(r"[^\W\d_]{3,}", text) if word not in _EMPTY)
    ends = r"(?<=ss)es$|(?<=\w{2}[^s])s$|(?<=\w{3})(?:ed|ing)$"
    found = {re.sub(ends, "", word)[:5] for word in words}
    return {_SAME.get(stem, stem) for stem in found}


def has_not(text: str) -> str:
    """The word that negates a text. "Not more than" is a limit and says no more than "at most"."""
    found = NOT.search(_LIMIT_WITH_NOT.sub(" ", text))
    return found[0] if found else ""


def is_negated(quote: str, sentence: str) -> bool:
    """Say whether the sentence repeats what the quote negates, and not another part of it."""
    said = stems(sentence)
    behind = [stems(" ".join(quote[one.end() :].split()[:6])) for one in NOT.finditer(quote)]
    return any(not words or 2 * len(words & said) >= len(words) for words in behind)


def range_ends(text: str) -> list[tuple[int, int]]:
    """Where the two numbers of "from 5 to 7" or "in a range of 5 and 7" stand."""
    return [(one.start("least"), one.start("most")) for one in _RANGE.finditer(text)]


def direction(text: str) -> str:
    """ "up" or "down", or nothing if the text speaks of both or of none."""
    found = {"up" if one["up"] else "down" for one in MOVE.finditer(text)}
    return found.pop() if len(found) == 1 else ""


def quality(text: str) -> str:
    """ "better" or "worse", or nothing if the text speaks of both or of none."""
    found = {"better" if one["better"] else "worse" for one in QUALITY.finditer(text)}
    return found.pop() if len(found) == 1 else ""


def clauses(text: str) -> list[str]:
    """The parts of a sentence that can each have a direction of their own."""
    return re.split(
        r"[;,]\s|\.\s+(?=[A-Z])|\b(?:while|whereas|but|although|due to|because|owing to|driven by"
        r"|as a result of|thanks to)\b", text,
    )  # fmt: skip


def limit_before(text: str) -> str:
    """ "most" or "least" if the text ends in a limit, such as "must be below"."""
    text = re.sub(r"\s*(?:HUF|EUR|USD|[€$])?\s*$", "", text)
    found = [one for one in _LIMITS.finditer(text) if len(text) - one.end() <= 4]
    if not found:
        return ""
    one = found[-1]
    is_most = one["most"] or (one["sign"] and one["sign"] in "<≤")
    return "most" if is_most else "least"
