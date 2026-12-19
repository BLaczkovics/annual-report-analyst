"""How a figure is written into an answer: the value, its source, and what one has to know."""

from collections.abc import Iterable, Iterator, Sequence
from decimal import Decimal

from analyst.ratios import words
from analyst.types import Calculation, Change, Fact, Figure, money

SHOWN = 5  # lines named as the reason for a change; the others are added up


def cite(figure: Figure, named: bool = False) -> str:
    """The value with its source, in place of a reference.

    The source begins with the name of the line as printed. The sentence around it is written by a
    model that may call it something else. `named`: the name stands in front of it anyway.
    """
    if isinstance(figure, Change):
        old, new = figure.old, figure.new
        text = [f"from {old.amount} in {old.year} to {new.amount} in {new.year}"]
        name = new.label
        facts = [old, new]
    else:
        text = []
        name = f"{figure.label} {figure.year}"
        facts = [*inputs(figure)]
    text = [*([] if named else [name]), *text]
    notes = [", ".join([*text, _source(facts)]) if text else _source(facts)]
    if isinstance(figure, Calculation) and (first := figure.original):
        notes.append(f"{first.amount} on the figures first published, {_source(first.inputs)}")
    if isinstance(figure, Fact):
        if figure.first_printed:
            notes.append(f"restated, first published as {figure.first_printed}")
        if figure.status == "unchecked":
            notes.append("no sum in the report checks this figure")
    return f"{figure.amount} ({'; '.join(notes)})"


def add(figure: Figure) -> str:
    """A figure that the sentence leaves out, as a sentence of its own."""
    name = figure.label[0].upper() + figure.label[1:]
    return f"{name}, {figure.company}, {figure.year}: {cite(figure, named=True)}."


def notes(figures: Sequence[Figure]) -> Iterator[str]:
    """Sentences to put below the answer: definitions, the lines behind a change, remarks."""
    for figure in figures:
        if isinstance(figure, Calculation):
            yield f"{figure.label[0].upper()}{figure.label[1:]} = {figure.formula}."
        if isinstance(figure, Change) and figure.parts:
            yield _effects(figure)
    remarks: dict[tuple[str, str], dict[str, None]] = {}
    for fact in (fact for figure in figures for fact in inputs(figure)):
        if fact.item and fact.remark:
            remarks.setdefault((fact.company, fact.remark), {})[words(fact.item)] = None
    for (company, remark), items in remarks.items():
        yield f"{company}, {_names([*items])}: {remark}."


def inputs(figure: Figure) -> tuple[Fact, ...]:
    """The printed figures behind a figure."""
    if isinstance(figure, Calculation):
        return figure.inputs
    return (figure.old, figure.new) if isinstance(figure, Change) else (figure,)


def _effects(change: Change) -> str:
    many = len(change.parts) > SHOWN + 1  # a single line left over is named as well
    shown, others = (change.parts[:SHOWN], change.parts[SHOWN:]) if many else (change.parts, ())
    parts = [f"{p.new.label} {money(p.effect, p.new, '+')}" for p in shown]
    if others:
        rest = sum((p.effect for p in others), Decimal(0))
        parts.append(f"{len(others)} other lines together {money(rest, change.new, '+')}")
    costs = any(p.effect != p.new.value - p.old.value for p in change.parts)
    sign = ", where a higher cost counts as negative" if costs else ""
    return (
        f"Effect of single lines on {change.new.label} of {change.company}, {change.year}{sign}:"
        f" {'; '.join(parts)}."
    )


def _source(facts: Iterable[Fact]) -> str:
    """Name each report once, with its pages."""
    pages: dict[str, set[int]] = {}
    for fact in facts:
        pages.setdefault(fact.report, set()).add(fact.page_pdf)
    texts = []
    for report, found in pages.items():
        numbers = _names([str(page) for page in sorted(found)])
        texts.append(f"{report}, PDF page{'s' if len(found) > 1 else ''} {numbers}")
    return "; ".join(texts)


def _names(words: Sequence[str]) -> str:
    return " and ".join([", ".join(words[:-1]), words[-1]] if len(words) > 1 else words)
