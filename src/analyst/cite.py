"""How a figure is written into an answer: the value, its source, and what one has to know."""

from collections.abc import Iterable, Iterator, Sequence

from analyst.ratios import words
from analyst.types import Calculation, Change, Fact, Figure, money

SHOWN = 5  # lines named as the reason for a change; the others are added up


def cite(figure: Figure) -> str:
    """The value with its source, in place of a reference."""
    if isinstance(figure, Change):
        source = _source([figure.old, figure.new])
        before, after = figure.old, figure.new
        return (
            f"{figure.amount} (from {before.amount} in {before.year}"
            f" to {after.amount} in {after.year}; {source})"
        )
    if isinstance(figure, Calculation):
        text = _source(figure.inputs)
        if first := figure.original:
            text += f"; {first.amount} on the figures first published, {_source(first.inputs)}"
        return f"{figure.amount} ({text})"
    unchecked = "; no sum in the report checks this figure" if figure.status == "unchecked" else ""
    return f"{figure.amount} ({_source([figure])}{unchecked})"


def notes(figures: Sequence[Figure]) -> Iterator[str]:
    """Sentences to put below the answer: definitions, the lines behind a change, remarks."""
    for figure in figures:
        if isinstance(figure, Calculation):
            yield f"{figure.label[0].upper()}{figure.label[1:]} = {figure.formula}."
        if isinstance(figure, Change) and figure.parts:
            yield _moved(figure)
    for fact in dict.fromkeys(fact for figure in figures for fact in inputs(figure)):
        if fact.item and fact.remark:
            yield f"{fact.company}, {words(fact.item)}: {fact.remark}."


def inputs(figure: Figure) -> tuple[Fact, ...]:
    """The printed figures behind a figure."""
    if isinstance(figure, Calculation):
        return figure.inputs
    return (figure.old, figure.new) if isinstance(figure, Change) else (figure,)


def _moved(change: Change) -> str:
    shown, others = change.parts[:SHOWN], change.parts[SHOWN:]
    parts = [f"{p.new.label} {money(p.effect, p.new, '+')}" for p in shown]
    if others:
        rest = sum((p.effect for p in others[1:]), others[0].effect)
        parts.append(f"{len(others)} other lines together {money(rest, change.new, '+')}")
    return (
        f"What moved {change.new.label} of {change.company}, {change.old.year} to"
        f" {change.new.year}: {'; '.join(parts)}."
    )


def _source(facts: Iterable[Fact]) -> str:
    """Name each report once, with its pages."""
    pages: dict[str, set[int]] = {}
    for fact in facts:
        pages.setdefault(fact.report, set()).add(fact.page_pdf)
    return "; ".join(
        f"{report}, PDF page{'s' if len(found) > 1 else ''} {_names(sorted(found))}"
        for report, found in pages.items()
    )


def _names(pages: Sequence[int]) -> str:
    words = [str(page) for page in pages]
    return " and ".join([", ".join(words[:-1]), words[-1]] if len(words) > 1 else words)
