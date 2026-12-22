"""Puts the answer together. The model has chosen and quoted; code writes every figure."""

import re
from collections.abc import Collection, Iterator, Sequence
from decimal import Decimal

from analyst import question as read
from analyst import tables
from analyst.cite import inputs, notes, say, table
from analyst.claims import all_names, is_named, is_similar, premise, ratio_with
from analyst.quotes import first_line, printed_lines
from analyst.statements import are, is_hidden, is_movement, moved, name, replies
from analyst.types import (
    Calculation,
    Change,
    Choice,
    Fact,
    Figure,
    Finding,
    Reading,
    SearchResult,
    money,
)

NO_AVERAGE = "I do not work out this average. These are the figures of the single years:"
OTHER_CURRENCY = "I do not convert currencies. The reports give this in {currency}:"
NOT_THIS = "I have no figure for exactly this: {quantity}. The closest I have:"
NOT_EXACTLY = "I have no figure for exactly what you ask. The closest I have:"
ALSO = "Also looked up, although you may mean something else:"
NOT_SO = "That is not so:"
MOST_SENTENCES = 4  # more figures than that are a table
MOST_SAID = 2  # movements named above a table
LONGEST_NAME = 8  # words; more than that is the whole question
_SPECIAL = re.compile(r"([\\`*_$~<>\[\]#|])")


def about_figures(
    question: str, figures: Sequence[Figure], added: Sequence[Figure], choice: Choice | None
) -> Iterator[str]:
    """Paragraphs: what answers the question, then every figure with its source."""
    similar = [figure for figure in figures if is_similar(question, figure, figures)]
    other = [f for f in figures if f in similar or _is_flagged(question, f, choice)]
    are_all_other = len(other) == len(figures)
    is_table = len(figures) + len(added) - len(other) * (not are_all_other) > MOST_SENTENCES
    lead, is_sure = _lead(question, figures, choice, is_table)
    wants_average = not similar and any(
        read.asks_for_an_average(question, all_names(f), f.company) for f in figures
    )
    if wants_average and (averages := _averages(question, figures)):
        lead, is_sure = averages, True
        wants_average = False
    if are_all_other:
        if figures and (similar or not is_sure):
            yield _not_this(question, figures, choice)
            lead = ""  # a statement about something else is no answer
        other = []
    main = [figure for figure in [*figures, *added] if figure not in other]
    if lead:
        yield lead
    if wants_average:
        yield NO_AVERAGE
    amounts = [fact for f in main if f.unit == "money" for fact in inputs(f)]
    if amounts and read.other_currency(question, amounts[0].currency):
        yield OTHER_CURRENCY.format(currency=amounts[0].currency)
    if main:
        yield _written(main)
    if other:
        yield f"{ALSO}\n\n{_written(other)}"


def _written(figures: Sequence[Figure]) -> str:
    if len(figures) > MOST_SENTENCES:
        return table(figures)
    sentences = [say(figure) for figure in figures]
    return sentences[0] if len(sentences) == 1 else "\n".join(f"- {text}" for text in sentences)


def _lead(
    question: str, figures: Sequence[Figure], choice: Choice | None, is_table: bool
) -> tuple[str, bool]:
    """What answers the question, and whether code worked it out from the question itself."""
    if wrong := _not_so(question, figures):
        return f"{NOT_SO} {' '.join(wrong)}", True
    possible = replies(figures, question)
    chosen = [text for text in choice.statements if text in possible] if choice else []
    found = {reply for reply in possible.values() if reply}
    if len(found) == 1 and (reason := [text for text in chosen if possible[text]]):
        return f"{found.pop()}. {' '.join(reason)}", True
    if is_table:  # a few of many movements say less than the table does
        movements = [text for text in chosen if is_movement(text)]
        dropped = movements if len(movements) > MOST_SAID else []
        return " ".join(text for text in chosen if text not in dropped), False
    # The sentence with the figure says it as well, unless it only says "changed by".
    shown = {moved(f) for f in figures if isinstance(f, Change) and (f.direction or is_hidden(f))}
    return " ".join(sentence for sentence in chosen if sentence not in shown), False


def _averages(question: str, figures: Sequence[Figure]) -> str:
    """The average of each amount over its years. Empty if it has no clear meaning.

    That is so for a single year, and for a ratio: years with a small denominator would count most.
    Figures that no sum checks are not calculated with.
    """
    lines: dict[tuple[str, str], dict[int, Fact | Calculation]] = {}
    names: dict[tuple[str, str], Collection[str]] = {}
    for figure in figures:
        ends = (figure.old, figure.new) if isinstance(figure, Change) else (figure,)
        if read.asks_for_an_average(question, all_names(figure), figure.company):
            lines.setdefault((figure.company, name(figure)), {}).update({e.year: e for e in ends})
            names[figure.company, name(figure)] = all_names(figure)
    sentences = []
    for (company, what), by_year in lines.items():
        asked = read.years_to_average(question, names[company, what], company, max(by_year))
        if asked is None:
            return ""
        years = sorted(year for year in by_year if not asked or year in asked)
        found = [by_year[year] for year in years]
        if len(found) < 2 or any(figure.unit != "money" for figure in found):
            return ""
        if any(fact.status == "unchecked" for figure in found for fact in inputs(figure)):
            return ""
        paid = all(isinstance(figure, Fact) and figure.is_turned for figure in found) and (
            len({figure.value > 0 for figure in found}) == 1  # not an income in one of the years
        )
        total = sum((abs(f.value) if paid else f.value for f in found), Decimal(0))
        amount = money(total / len(found), inputs(found[-1])[0])
        listed = f"{', '.join(map(str, years[:-1]))} and {years[-1]}"
        sentences.append(
            f"{company}'s average {what} {are(what)} {amount}, the average of the figures for"
            f" {listed}"
        )
    return f"{'. '.join(sentences)}:" if sentences and read.asks_for_a_mean(question) else ""


def _not_so(question: str, figures: Sequence[Figure]) -> list[str]:
    """The question takes for granted that a line rose, and it fell, or the other way round."""
    lines: dict[str, list[tuple[str, bool]]] = {}
    for figure in figures:
        if isinstance(figure, Change) and (said := premise(question, figure)):
            opposite = {"rose": " fell ", "fell": " rose "}[said]
            text = moved(figure)
            lines.setdefault(name(figure), []).append((text, opposite in text))
    # If one of two companies or years moved as the question says, that one is meant.
    wrong = [found for found in lines.values() if all(is_wrong for _, is_wrong in found)]
    return [text for found in wrong for text, _ in found]


def _is_flagged(question: str, figure: Figure, choice: Choice | None) -> bool:
    """The model says that it is something else. It says so too often, also of what is named."""
    if isinstance(figure, Calculation) and figure.signs:  # worked out for this very question
        return False
    flagged = choice is not None and name(figure) in choice.other
    return flagged and not is_named(question, figure)


def _not_this(question: str, figures: Sequence[Figure], choice: Choice | None) -> str:
    """Name what is asked for, in the words of the question."""
    ratios = [found for figure in figures if (found := ratio_with(question, figure, figures))]
    quantity = ratios[0] if ratios else choice.quantity.strip(" .?") if choice else ""
    if read.contains(question, quantity) and len(quantity.split()) <= LONGEST_NAME:
        return NOT_THIS.format(quantity=plain(quantity))
    return NOT_EXACTLY


def about_text(search: SearchResult, reading: Reading) -> Iterator[str]:
    """Paragraphs: what the passages say, and what they do not."""
    topic = plain(search.topic)
    lines = [
        f"- {plain(f.sentence)} ({f.passage.report}, PDF page {f.passage.page_pdf})"
        for f in reading.findings
    ]
    if reading.stated == "no":
        nothing = (
            f"I found no passage in {search.company}'s reports that answers what you ask about"
            f" this: {topic}."
        )
        if lines:  # the reader can judge better than the model whether they help
            yield f"{nothing} The closest passages say:\n\n" + "\n".join(lines)
        else:
            yield f"{nothing} The closest: {_where(search)}."
        return
    if lines:
        yield (
            f"From the text of {search.company}'s reports, where no sum checks the numbers:\n\n"
            + "\n".join(lines)
        )
        if reading.stated == "partly":  # the model's word for what is missing was often wrong
            yield f"These passages answer only a part of this: {topic}."


def _where(search: SearchResult) -> str:
    reports = {passage.year: passage.report for passage in search.found}
    pages = search.pages()
    return "; ".join(f"{reports[year]}, PDF page {pages[year]}" for year in pages)


def below(figures: Sequence[Figure]) -> Iterator[str]:
    """Definitions, the lines behind a change, and remarks, as one list."""
    if found := list(dict.fromkeys(notes(figures))):
        yield "\n".join(f"- {note}" for note in found)


def plain(text: str) -> str:
    """Text of a report or of the model, so that no sign in it changes how the page looks."""
    return _SPECIAL.sub(r"\\\1", " ".join(text.split()))


def shown(finding: Finding) -> Finding:
    """The words of the report in place of a sentence that did not pass its checks.

    A row of a table comes with the lines above it, because its numbers say nothing without them.
    """
    passage, lines = finding.passage, printed_lines(finding)
    first = first_line(finding)
    rows = [tables.read(passage.text, line, passage.year, first) for line in lines]
    row = next((row for row in rows if row and len(row.cells) > 1), None)
    above = [line for line in row.above if line not in lines] if row and row.has_header else []
    text = " | ".join([*above, " ".join(finding.quote.split())])
    return finding.model_copy(update={"sentence": f'"{text}"'})
