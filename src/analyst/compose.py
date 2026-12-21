"""Puts the answer together. The model has chosen and quoted; code writes every figure."""

import re
from collections.abc import Iterator, Sequence

from analyst import question as read
from analyst.cite import notes, say
from analyst.ratios import RATIOS, words
from analyst.statements import moved, name, statements
from analyst.types import Change, Choice, Figure, Finding, Reading, SearchResult

NO_AVERAGE = "I do not work out averages. These are the figures of the single years:"
NOT_THIS = "I have no figure for exactly this: {quantity}. The closest I have:"
NOT_EXACTLY = "I have no figure for exactly what you ask. The closest I have:"
ALSO = "Also looked up, although you may mean something else:"
NOT_SO = "That is not so:"
LONGEST_NAME = 8  # words; more than that is the whole question
_SPECIAL = re.compile(r"([\\`*_$~<>\[\]#|])")


def about_figures(
    question: str, figures: Sequence[Figure], added: Sequence[Figure], choice: Choice | None
) -> Iterator[str]:
    """Paragraphs: what answers the question, then every figure with its source."""
    lead = _lead(question, figures, choice)
    if lead:
        yield lead
    other = _other(question, figures, choice)
    if any(read.asks_for_an_average(question, name(figure)) for figure in figures):
        yield NO_AVERAGE
    elif other and len(other) == len(figures) and not lead.startswith(("Yes", "No", NOT_SO)):
        yield _not_this(question, figures, choice)
        other = []
    elif len(other) == len(figures):
        other = []
    if main := [say(figure) for figure in [*figures, *added] if figure not in other]:
        yield _list(main)
    if other:
        yield f"{ALSO}\n\n{_list([say(figure) for figure in other])}"


def _list(sentences: Sequence[str]) -> str:
    return sentences[0] if len(sentences) == 1 else "\n".join(f"- {text}" for text in sentences)


def _lead(question: str, figures: Sequence[Figure], choice: Choice | None) -> str:
    if wrong := _not_so(question, figures):
        return f"{NOT_SO} {' '.join(wrong)}"
    possible = statements(figures, question)
    chosen = [s for s in choice.statements if s in possible] if choice else []
    if choice and chosen and choice.reply != "neither" and read.is_yes_or_no(question):
        return f"{choice.reply.capitalize()}. {' '.join(chosen)}"
    shown = {moved(figure) for figure in figures if isinstance(figure, Change)}
    return " ".join(sentence for sentence in chosen if sentence not in shown)


def _not_so(question: str, figures: Sequence[Figure]) -> list[str]:
    """The question says that a line rose, and it fell, or the other way round.

    Only a question such as "why did it fall" takes this for granted. "Did it fall?" does not.
    """
    said = read.says_direction(question)
    if not said or read.is_yes_or_no(question):
        return []
    lines: dict[tuple[str, str], list[str]] = {}
    for figure in figures:
        if isinstance(figure, Change):
            lines.setdefault((figure.company, name(figure)), []).append(moved(figure))
    if len({line for _, line in lines}) != 1:  # which of them is meant is not known
        return []
    opposite = {"rose": " fell ", "fell": " rose "}[said]
    wrong = [found for found in lines.values() if all(opposite in text for text in found)]
    return [text for found in wrong for text in found]


def _other(question: str, figures: Sequence[Figure], choice: Choice | None) -> list[Figure]:
    """The figures that are not what is asked for.

    The model says so too often, so a figure that the question names is never one of them, unless
    it is only one side of the ratio that is asked for, or EBITDA in place of EBIT.
    """

    def is_other(line: str) -> bool:
        if read.ratio_with(question, line) or (read.means_ebit(question) and "EBITDA" in line):
            return True
        flagged = choice is not None and line in choice.other
        return flagged and not _is_named(question, line)

    return [figure for figure in figures if is_other(name(figure))]


def _not_this(question: str, figures: Sequence[Figure], choice: Choice | None) -> str:
    """Name what is asked for, in the words of the question."""
    ratios = [found for figure in figures if (found := read.ratio_with(question, name(figure)))]
    quantity = ratios[0] if ratios else choice.quantity.strip(" .?") if choice else ""
    if read.contains(question, quantity) and len(quantity.split()) <= LONGEST_NAME:
        return NOT_THIS.format(quantity=plain(quantity))
    return NOT_EXACTLY


def _is_named(question: str, line: str) -> bool:
    """Say whether the question uses this name, or another usual one, such as "leverage"."""
    meanings = [ratio.meaning for key, ratio in RATIOS.items() if words(key) == line]
    usual = [part.strip() for text in meanings for part in re.split(r",| or ", text)]
    return any(read.contains(question, text) for text in [line, *usual])


def about_text(search: SearchResult, reading: Reading) -> Iterator[str]:
    """Paragraphs: what the passages say, and what they do not."""
    topic = plain(search.topic)
    if reading.stated == "no":
        yield (
            f"I found no passage in {search.company}'s reports that states this: {topic}."
            f" The closest: {_where(search)}."
        )
        return
    if reading.findings:
        lines = [
            f"- {plain(f.sentence)} ({f.passage.report}, PDF page {f.passage.page_pdf})"
            for f in reading.findings
        ]
        yield (
            f"From the text of {search.company}'s reports, where no sum checks the numbers:\n\n"
            + "\n".join(lines)
        )
    if reading.stated == "partly":  # what is missing is the model's word, and not always right
        missing = plain(reading.not_stated.strip(" ."))
        probably = f" Probably missing: {missing}." if missing else ""
        yield f"These passages answer only a part of this: {topic}.{probably}"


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
    """The words of the report in place of a sentence that did not pass its checks."""
    return finding.model_copy(update={"sentence": f'"{" ".join(finding.quote.split())}"'})
