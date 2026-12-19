"""How a figure is written into an answer: the value, its source, and what one has to know."""

from collections import Counter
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
    text = [] if named else [f"{figure.label} {figure.year}"]
    notes: list[str] = []
    match figure:
        case Change():
            old, new = figure.old, figure.new
            direction = f"{figure.direction} " if figure.direction else ""
            text = [] if named else [new.label]
            text.append(f"{direction}from {old.amount} in {old.year} to {new.amount} in {new.year}")
            for one in (old, new):
                if isinstance(one, Fact) and one.first_printed:
                    notes.append(f"{one.year} restated, first published as {one.first_printed}")
                if isinstance(one, Calculation) and one.original:
                    first = one.original.amount
                    notes.append(f"{one.year} on the figures first published: {first}")
        case Calculation():
            if first_ := figure.original:
                source = _source(first_.inputs)
                notes.append(f"{first_.amount} on the figures first published, {source}")
        case Fact():
            if figure.first_printed:
                notes.append(f"restated, first published as {figure.first_printed}")
            if figure.status == "unchecked":
                notes.append("no sum in the report checks this figure")
    return f"{figure.amount} ({'; '.join([', '.join([*text, _source(inputs(figure))]), *notes])})"


def add(figure: Figure) -> str:
    """A figure that the sentence leaves out, as a sentence of its own."""
    name = figure.label[0].upper() + figure.label[1:]
    return f"{name}, {figure.company}, {figure.year}: {cite(figure, named=True)}."


def notes(figures: Sequence[Figure]) -> Iterator[str]:
    """Sentences to put below the answer: definitions, the lines behind a change, remarks."""
    for figure in figures:
        ratio = figure.new if isinstance(figure, Change) else figure
        if isinstance(ratio, Calculation):
            yield f"{ratio.label[0].upper()}{ratio.label[1:]} = {ratio.formula}."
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
    if isinstance(figure, Change):
        return inputs(figure.old) + inputs(figure.new)
    return (figure,)


def _effects(change: Change) -> str:
    many = len(change.parts) > SHOWN + 1  # a single line left over is named as well
    shown, others = (change.parts[:SHOWN], change.parts[SHOWN:]) if many else (change.parts, ())
    labels = Counter(part.new.label for part in change.parts)
    parts = []
    for part in shown:
        name = part.new.label
        if labels[name] > 1:  # such as current and non-current assets of the same kind
            name += f" ({part.old.printed} to {part.new.printed})"
        parts.append(f"{name} {money(part.effect, part.new, '+')}")
    if others:
        rest = sum((p.effect for p in others), Decimal(0))
        parts.append(f"{len(others)} other lines together {money(rest, shown[0].new, '+')}")
    costs = isinstance(change.new, Fact) and any(  # for a ratio, the formula says it
        part.effect != part.new.value - part.old.value for part in change.parts
    )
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
