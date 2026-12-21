"""How a figure is written into an answer: the value, its source, and what one has to know."""

from collections import Counter
from collections.abc import Iterable, Iterator, Sequence
from decimal import Decimal

from analyst.ratios import words
from analyst.statements import are, is_hidden, name
from analyst.types import Calculation, Change, Fact, Figure, money

SHOWN = 5  # lines named as the reason for a change; the others are added up


def cite(figure: Figure) -> str:
    """The value with its source, which begins with the name of the line as printed."""
    text = [f"{figure.label} {figure.year}"]
    notes: list[str] = []
    match figure:
        case Change():
            old, new = figure.old, figure.new
            direction = f"{figure.direction} " if figure.direction else ""
            text = [new.label]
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


def say(figure: Figure) -> str:
    """The figure as a sentence, under the name of its line."""
    what = name(figure)
    if isinstance(figure, Change):
        verb = {"up": "rose by", "down": "fell by", None: "changed by"}[figure.direction]
        if is_hidden(figure):
            verb = "hardly changed, by"
        return f"{figure.company}'s {what} {verb} {cite(figure)}."
    return f"{figure.company}'s {what} in {figure.year} {are(what)} {cite(figure)}."


def notes(figures: Sequence[Figure]) -> Iterator[str]:
    """Sentences to put below the answer: definitions, the lines behind a change, remarks.

    One sentence holds all remarks about the lines of a company: five of them hid the answer.
    """
    for figure in figures:
        ratio = figure.new if isinstance(figure, Change) else figure
        if isinstance(ratio, Calculation):
            yield f"{ratio.label[0].upper()}{ratio.label[1:]} = {ratio.formula}."
        if isinstance(figure, Change) and figure.parts:
            yield _effects(figure)
    remarks: dict[str, dict[str, dict[str, None]]] = {}
    for fact in (fact for figure in figures for fact in inputs(figure)):
        if fact.item and fact.remark:
            same = remarks.setdefault(fact.company, {}).setdefault(fact.remark, {})
            same[words(fact.item)] = None
    for company, found in remarks.items():
        texts = [f"{_names([*items])} ({remark})" for remark, items in found.items()]
        yield f"How {company} draws these lines: {'; '.join(texts)}."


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
        line = part.new.label
        if labels[line] > 1:  # such as current and non-current assets of the same kind
            line += f" ({part.old.printed} to {part.new.printed})"
        parts.append(f"{line} {money(part.effect, part.new, '+')}")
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
