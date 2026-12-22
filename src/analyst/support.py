"""Says whether a quote supports the sentence that the model made of it. No model is involved.

The quote is real, but a number of it can be given for the wrong year, with the wrong sign or
unit, or for something else, and a reason can be added. Where code cannot tell, it does not guess:
the sentence is not shown, and the words of the report stand in its place.
"""

import re
from collections.abc import Iterator, Sequence
from itertools import chain

from analyst import prose, rows, tables, wording
from analyst.amounts import amounts
from analyst.quotes import first_line, printed_lines
from analyst.types import Finding
from analyst.wording import stems

_MOL_SEGMENTS = (
    "Upstream", "Downstream", "Gas Midstream", "Consumer Services", "Circular Economy Services",
)  # fmt: skip
_ALSO = {  # other words for the same segment
    "Upstream": "Upstream|exploration|production|E&P",
    "Downstream": "Downstream|refin|petrochemical",
    "Gas Midstream": "Midstream|gas transmission|FGSZ",
    "Consumer Services": "Consumer|retail|service station|filling station",
    "Circular Economy Services": "Circular|waste",
}
_MVM_DIVISIONS = ("Wholesale", "Retail", "Generation", "Infrastructure", "International")
_OF_A_SEGMENT = re.compile(
    r"\bEBITDA\b|\bEBIT\b|operating profit|\bcapex\b|capital expenditure|revenue", re.IGNORECASE
)
_GENERAL = stems(
    "EBITDA EBIT operating profit capex capital expenditure revenue clean CCS based excluding"
    " special items"
)
_PHYSICAL = {
    "kt": "kt", "kiloton": "kt", "kilotons": "kt", "kilotonnes": "kt", "thousand tonnes": "kt",
    "thousand tons": "kt", "tonnes": "t", "tons": "t", "gwh": "gwh", "twh": "twh", "mwh": "mwh",
    "tj": "tj", "mw": "mw", "gw": "gw", "mboepd": "mboepd", "mcm": "mcm", "bcm": "bcm",
    "barrels": "bbl", "bbl": "bbl", "cubic metres": "m3",
}  # fmt: skip
_PHYSICAL_UNIT = rf"\b(?:{'|'.join(sorted(_PHYSICAL, key=len, reverse=True))})\b"
_PLACES = tuple(
    re.compile(rf"\b(?:{words})\b")
    for words in (
        "Hungar(?:y|ian)", "Croatian?", "Slovak(?:ian?)?", "Slovenian?", "Romanian?", "Serbian?",
        "Czech(?:ia)?", "Poland|Polish", "Austrian?", "German(?:y)?", "Ital(?:y|ian)", "Russian?",
        "Pakistani?", "Ukrain(?:e|ian)", "EU|Europe(?:an)?", "Chin(?:a|ese)", "Iraqi?",
        "Azerbaijani?", "Bulgarian?", "Turk(?:ey|ish)", "Kazakh(?:stan)?",
    )
)  # fmt: skip
_DIVISION = re.compile(r"\s*(?:business )?division\b", re.IGNORECASE)
_NO_PART = stems("electric electricity energy natural gas power activity business other indicators")
_BECAUSE_OF = re.compile(r"\b(?:due|driven|because|thanks|support\w*|result\w*|offset\w*)\b", re.I)
_ACTIVITY = re.compile(r"^[A-Z][a-z]+(?: [a-z]+){1,5}$", re.MULTILINE)  # a heading inside a passage
_BULLET = re.compile(r"\s*(?:•|o\s)")
_MOVES_CASH = re.compile(  # "reduced the cash flow by", but not "the cash flow was reduced"
    r"\b(?:reduc|decreas|increas|lower|rais|improv|boost|add|cut)\w*\s(?:[\w’']+\s){0,4}?cash\b",  # noqa: RUF001
    re.IGNORECASE,
)
_COMPARED = re.compile(
    r"\b(?:compar\w+|than|versus|vs|against|year[- ]on[- ]year|(?:previous|prior|preceding)"
    r"[- ](?:year|period)|(?:year|period) (?:before|earlier))\b",
    re.IGNORECASE,
)
_CLAUSE = re.compile(r"[;.]\s+(?=[A-Z•])|,?\s+\b(?:while|whereas|alongside)\b")
_LONGEST_NAME = 80  # letters: a longer line with one number is running text


def problem(finding: Finding) -> str | None:
    """The first reason why the quote does not support the sentence."""
    passage, first = finding.passage, first_line(finding)
    lines = printed_lines(finding)
    read = [tables.read(passage.text, line, passage.year, first) for line in lines]
    found = [row for row in read if row]
    if all(len(row.cells) == 1 for row in found) and _is_text(finding.quote, found):
        found = []
    units = [*lines, *(line for row in found for line in row.above)]
    about = rows.problems(finding, found) if found else prose.problems(finding)
    return next(chain(about, _physical_units(finding, units), _in_general(finding)), None)


def _is_text(quote: str, found: Sequence[tables.Row]) -> bool:
    """Lines of a sentence can end in a number and look like rows with one cell."""
    return bool(re.search(r"[a-z)\d][.;](?:\s|$)", quote)) or any(
        len(row.label) > _LONGEST_NAME or re.fullmatch(r"20\d\d", row.cells[0]) for row in found
    )


def _in_general(finding: Finding) -> Iterator[str]:
    sentence, quote = finding.sentence, finding.quote
    around = f"{quote} {finding.passage.section}"
    if (word := wording.MEANING.search(sentence)) and not wording.MEANING.search(quote):
        yield f"{word[0]!r} adds a meaning that the quote does not have"
    yield from _segment(finding)
    yield from _of_one_segment(finding)
    yield from _narrower(finding)
    yield from _part_of_a_change(finding)
    yield from _cause(finding)
    said = [one for one in _PLACES if one.search(sentence)]
    if (
        said
        and any(one.search(quote) for one in _PLACES)
        and not any(one.search(around) for one in said)
    ):
        yield "the quote is about another country"
    if (word := wording.SUM.search(sentence)) and not wording.SUM.search(around):
        is_row = len(tables.cells(quote)[1]) > 1 and "total" in finding.passage.text.casefold()
        in_total = word[0].casefold() in ("in total", "altogether")
        is_total = in_total and (is_row or "total" in around.casefold())
        if not is_total:
            yield f"{word[0]!r} is a calculation that the quote does not have"
    yield from _additions(finding)


def _segment(finding: Finding) -> Iterator[str]:
    """The EBITDA of a segment may not be given as that of the group."""
    sentence, passage = finding.sentence.casefold(), finding.passage
    if not amounts(sentence) or not _OF_A_SEGMENT.search(sentence):
        return
    around = f"{passage.section} {passage.text}".casefold()
    segments = _MOL_SEGMENTS if passage.company == "MOL" else _MVM_DIVISIONS
    said = [segment for segment in segments if segment.casefold() in sentence]
    for segment in said:
        if segment.casefold() not in around:
            yield f"the passage does not speak of {segment}"
    label, values = tables.cells(finding.quote)
    is_named = values and (stems(label) - _GENERAL) & stems(sentence)
    for segment in _MOL_SEGMENTS if passage.company == "MOL" else ():
        about = re.search(rf"\b{segment}\b", f"{finding.quote} {passage.section}", re.IGNORECASE)
        if about and not said and not is_named:
            yield f"this is about {segment}"


def _of_one_segment(finding: Finding) -> Iterator[str]:
    """ "Investments in Downstream reached 316" became "the investments of the MOL Group"."""
    sentence, quote = finding.sentence, finding.quote
    if finding.passage.company != "MOL" or len(tables.cells(quote)[1]) > 1:
        return
    for claimed in amounts(sentence):
        front = [quote[: one.start] for one in amounts(quote) if one.number == claimed.number]
        if not claimed.currency or len(front) != 1 or _BECAUSE_OF.search(front[0]):
            continue
        named = [one for one in _MOL_SEGMENTS if re.search(rf"\b{one}\b", front[0], re.I)]
        if len(named) == 1 and not re.search(rf"\b(?:{_ALSO[named[0]]})", sentence, re.I):
            yield f"this is about {named[0]}"


def _narrower(finding: Finding) -> Iterator[str]:
    """ "Sales of the wholesale division rose" became "MVM's sales rose"."""
    sentence, passage = finding.sentence, finding.passage
    path = [re.sub(r"^[\d.]+\s*", "", one) for one in passage.section.split(" > ")]
    division = next((one for one in path if _DIVISION.search(one)), "")
    is_measure = _OF_A_SEGMENT.search(sentence)
    has_money = any(one.currency or (is_measure and not one.percent) for one in amounts(sentence))
    if not division or not has_money or any(place.search(sentence) for place in _PLACES):
        return
    said, name = stems(sentence), _DIVISION.sub("", division)
    whole = stems(name)
    part = stems(path[-1]) - _NO_PART - whole if path[-1] != division else set()
    is_of_group = re.search(rf"\b{passage.company}\b|\bthe group\b", sentence, re.IGNORECASE)
    activities = stems(" ".join(_ACTIVITY.findall(passage.text))) - _NO_PART
    if is_of_group and not said & (whole | part | activities):
        yield f"this is about {name}"
    elif part & stems(finding.quote) and not said & part and is_measure:
        yield f"this is about {path[-1]}"


def _part_of_a_change(finding: Finding) -> Iterator[str]:
    """ "Cash flow is 737 down, because inventories reduced it by 185": 185 is no amount of 2025."""
    sentence, lines = finding.sentence, finding.passage.text.splitlines()
    here = first_line(finding)
    if not (_MOVES_CASH.search(sentence) and amounts(sentence) and _BULLET.match(lines[here])):
        return
    lead = " ".join(lines[:here]).split("•")[0]
    if _COMPARED.search(lead) and not _COMPARED.search(sentence):
        yield "the list explains a change against the year before: say what it is compared with"


def _cause(finding: Finding) -> Iterator[str]:
    """A reason has to be in the quote, for the same thing."""
    sentence, quote = finding.sentence, finding.quote
    if not (word := wording.CAUSE.search(sentence)):
        return
    if not wording.CAUSE_IN_QUOTE.search(quote):
        yield f"{word[0]!r} gives a cause that the quote does not give"
        return
    company = stems(finding.passage.company)
    parts = [stems(sentence[: word.start()]) - company, stems(sentence[word.end() :]) - company]
    known = stems(f"{quote} {finding.passage.section}")
    clauses = [stems(clause) for clause in _CLAUSE.split(quote)]
    places = [max(range(len(clauses)), key=lambda n: len(clauses[n] & part)) for part in parts]
    effect, cause = (clauses[place] for place in places)
    is_apart = len(effect & parts[0]) > len(cause & parts[0]) and len(cause & parts[1]) > len(
        effect & parts[1]
    )
    is_new = any(len(part - known) > max(1, len(part) / 2) for part in parts)
    named = stems(re.split(r"[,;]", sentence[word.end() :])[0]) - company
    is_new = is_new or (len(named - known) > 1 and 2 * len(named - known) > len(named))
    if (places[0] != places[1] and is_apart) or is_new:
        yield f"{word[0]!r} connects things that the quote does not connect"


def _additions(finding: Finding) -> Iterator[str]:
    """A superlative, a number in words, or a whole clause that the quote does not have."""
    sentence, section = finding.sentence, finding.passage.section
    around = f"{finding.quote} {section}".casefold()
    for word in wording.SUPERLATIVE.findall(sentence):
        first = word.casefold().split()[0]
        same = next((group for group in wording.SAME_SUPERLATIVE if first in group), (first,))
        if not any(one in around for one in same):
            yield f"{word!r} is not in the quote"
    for word, digit in wording.NUMBER_WORDS.items():
        said = re.search(rf"\b{word}\b", sentence, re.IGNORECASE)
        if said and not re.search(rf"\b(?:{word}|{digit})\b", around):
            yield f"{word!r} is not in the quote"
    known_months = set(wording.MONTH.findall(f"{section} {finding.passage.text}"))
    # A year of the reports ends on 31 December, also where the quote only names the year.
    for month in set(wording.MONTH.findall(wording.YEAR_END.sub("", sentence))) - known_months:
        yield f"{month} is not in the quote"
    known = stems(f"{around} {finding.passage.company}")
    clauses = re.split(
        r",\s+(?=(?:and|which|with|in line|as|while|but|because|so|making|including|contribut\w+"
        r"|leading|resulting)\b)|\band to\b|\bwith a\b",
        sentence,
    )
    for clause in clauses[1:]:
        own = stems(wording.MOVE.sub(" ", clause))
        if len(own - known) > 1 and len(own - known) > 0.6 * len(own) and not amounts(clause):
            yield f"{' '.join(clause.split())[:60]!r} is not in the quote"


def _physical_units(finding: Finding, printed: Sequence[str]) -> Iterator[str]:
    """Tonnes for kilotonnes, or GWh for TJ."""
    found = re.findall(_PHYSICAL_UNIT, "\n".join(printed), re.IGNORECASE)
    known = {_PHYSICAL[unit.casefold()] for unit in found}
    scale = r"(?:(?:million|billion|mn|bn)\s*)?"
    for unit in re.findall(rf"\d\s*{scale}({_PHYSICAL_UNIT})", finding.sentence, re.IGNORECASE):
        if known and _PHYSICAL[unit.casefold()] not in known:
            yield f"the quote does not say {unit}"
