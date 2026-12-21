"""Puts the answer together. The model has chosen and quoted; code writes every figure."""

import re
from collections.abc import Iterator, Sequence

from analyst import question as read
from analyst.cite import notes, say
from analyst.claims import all_names, is_named, premise
from analyst.statements import is_hidden, moved, name, replies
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
    lead, is_sure = _lead(question, figures, choice)
    similar = [figure for figure in figures if _is_only_similar(question, figure, figures)]
    other = [f for f in figures if f in similar or _is_flagged(question, f, choice)]
    if len(other) == len(figures):
        if figures and (similar or not is_sure):
            yield _not_this(question, figures, choice)
            lead = ""  # a statement about something else is no answer
        other = []
    if lead:
        yield lead
    if not similar and any(read.asks_for_an_average(question, all_names(f)) for f in figures):
        yield NO_AVERAGE
    if main := [say(figure) for figure in [*figures, *added] if figure not in other]:
        yield _list(main)
    if other:
        yield f"{ALSO}\n\n{_list([say(figure) for figure in other])}"


def _list(sentences: Sequence[str]) -> str:
    return sentences[0] if len(sentences) == 1 else "\n".join(f"- {text}" for text in sentences)


def _lead(question: str, figures: Sequence[Figure], choice: Choice | None) -> tuple[str, bool]:
    """What answers the question, and whether code worked it out from the question itself."""
    if wrong := _not_so(question, figures):
        return f"{NOT_SO} {' '.join(wrong)}", True
    possible = replies(figures, question)
    chosen = [text for text in choice.statements if text in possible] if choice else []
    found = {reply for reply in possible.values() if reply}
    if len(found) == 1 and (reason := [text for text in chosen if possible[text]]):
        return f"{found.pop()}. {' '.join(reason)}", True
    # The sentence with the figure says it as well, unless it only says "changed by".
    shown = {moved(f) for f in figures if isinstance(f, Change) and (f.direction or is_hidden(f))}
    return " ".join(sentence for sentence in chosen if sentence not in shown), False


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


def _is_only_similar(question: str, figure: Figure, figures: Sequence[Figure]) -> bool:
    """One side of the ratio that is asked for, or EBITDA in place of EBIT."""
    has_ebit = any(name(f).startswith("operating") for f in figures)
    return bool(_ratio(question, figure, figures)) or (
        read.means_ebit(question) and "EBITDA" in name(figure) and not has_ebit
    )


def _ratio(question: str, figure: Figure, figures: Sequence[Figure]) -> str:
    """The ratio that is asked for, if this figure is only one side of it."""
    found = read.ratio_with(question, all_names(figure))
    if not found or is_named(question.replace(found[0], ""), figure):
        return ""
    ratio, other_side = found
    known = {text.casefold() for f in figures for text in [f.company, *all_names(f)]}
    return "" if other_side.casefold() in known | {"loss"} else ratio


def _is_flagged(question: str, figure: Figure, choice: Choice | None) -> bool:
    """The model says that it is something else. It says so too often, also of what is named."""
    flagged = choice is not None and name(figure) in choice.other
    return flagged and not is_named(question, figure)


def _not_this(question: str, figures: Sequence[Figure], choice: Choice | None) -> str:
    """Name what is asked for, in the words of the question."""
    ratios = [found for figure in figures if (found := _ratio(question, figure, figures))]
    quantity = ratios[0] if ratios else choice.quantity.strip(" .?") if choice else ""
    if read.contains(question, quantity) and len(quantity.split()) <= LONGEST_NAME:
        return NOT_THIS.format(quantity=plain(quantity))
    return NOT_EXACTLY


def about_text(search: SearchResult, reading: Reading) -> Iterator[str]:
    """Paragraphs: what the passages say, and what they do not."""
    topic = plain(search.topic)
    if reading.stated == "no":
        yield (
            f"I found no passage in {search.company}'s reports that answers what you ask about"
            f" this: {topic}. The closest: {_where(search)}."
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
    """The words of the report in place of a sentence that did not pass its checks."""
    return finding.model_copy(update={"sentence": f'"{" ".join(finding.quote.split())}"'})
