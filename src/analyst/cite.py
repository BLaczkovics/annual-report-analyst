"""How a figure is written into an answer: the value, its source, and what one has to know."""

from collections import Counter
from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass, field
from decimal import Decimal

from analyst.ratios import counted, words
from analyst.statements import are, is_hidden, name
from analyst.types import PAYMENTS, SCALE_NAMES, Calculation, Change, Fact, Figure, money, rounded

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
                where = source(first_.inputs)
                notes.append(f"{first_.amount} on the figures first published, {where}")
        case Fact():
            if figure.first_printed:
                notes.append(f"restated, first published as {figure.first_printed}")
            if figure.status == "unchecked":
                notes.append("no sum in the report checks this figure")
    return f"{figure.amount} ({'; '.join([', '.join([*text, source(inputs(figure))]), *notes])})"


def say(figure: Figure) -> str:
    """The figure as a sentence, under the name of its line."""
    what = name(figure)
    if isinstance(figure, Calculation) and figure.signs:
        where = source(figure.inputs)
        return f"{figure.company}, {figure.year}: {what} = {figure.amount} ({where})."
    if isinstance(figure, Change):
        verb = {"up": "rose by", "down": "fell by", None: "changed by"}[figure.direction]
        if is_hidden(figure):
            verb = "hardly changed, by"
        return f"{figure.company}'s {what} {verb} {cite(figure)}."
    return f"{figure.company}'s {what} in {figure.year} {are(what)} {cite(figure)}."


def table(figures: Sequence[Figure]) -> str:
    """One row for each line of a company, one column for each year or change, then the sources."""
    rows: dict[tuple[str, str], _Row] = {}
    for figure in figures:
        ends = (figure.old, figure.new) if isinstance(figure, Change) else (figure,)
        unit = _unit(ends[-1])
        row = rows.setdefault(
            (figure.company, f"{name(figure)}{f', {unit}' if unit else ''}"), _Row()
        )
        for end in ends:
            row.versions.setdefault(end.year, {})[_report(end)] = end
        if isinstance(figure, Change):
            row.changes[figure.year] = figure
    years = sorted({year for row in rows.values() for year in row.versions})
    periods = sorted({period for row in rows.values() for period in row.changes})
    lines = [["Company", "Figure", *map(str, years)]]
    moved = [["Company", "Change in", *periods]]  # one table for both runs over the edge
    sources: dict[tuple[str, str], list[str]] = {}  # lines from the same pages share an entry
    for (company, what), row in rows.items():
        cells = [_value(row.latest(year)) if year in row.versions else "" for year in years]
        lines.append([company, what, *cells])
        if row.changes:
            cells = [_moved(row, period) if period in row.changes else "" for period in periods]
            moved.append([company, what, *cells])
        sources.setdefault((company, _places(row)), []).append(_printed_name(row))
    below = [f"- {company}, {', '.join(n)}: {where}" for (company, where), n in sources.items()]
    parts = [_drawn(lines), *([_drawn(moved)] if periods else []), "Sources:", "\n".join(below)]
    return "\n\n".join(parts)


def _drawn(lines: Sequence[Sequence[str]]) -> str:
    head, *rows = [f"| {' | '.join(cell(text) for text in line)} |" for line in lines]
    return "\n".join([head, "|---|---|" + "--:|" * (len(lines[0]) - 2), *rows])


@dataclass
class _Row:
    """A line of a table. A year can stand in two reports with different values."""

    versions: dict[int, dict[str, Fact | Calculation]] = field(default_factory=dict)
    changes: dict[str, Change] = field(default_factory=dict)

    def latest(self, year: int) -> Fact | Calculation:
        return self.versions[year][max(self.versions[year])]  # the titles end with the year


def _report(figure: Fact | Calculation) -> str:
    return inputs(figure)[0].report  # a ratio has all its inputs from one


def cell(text: str) -> str:
    """A bar in a label would shift all figures of a table by one column."""
    return text.replace("|", "\\|")


def _unit(figure: Fact | Calculation) -> str:
    """The currency and the scale, if they are not written behind every value."""
    if isinstance(figure, Calculation) and figure.unit != "money":
        return ""
    like = figure.inputs[0] if isinstance(figure, Calculation) else figure
    return f"{like.currency}{SCALE_NAMES[like.scale]}"


def _value(figure: Fact | Calculation) -> str:
    if isinstance(figure, Calculation):
        if figure.unit != "money":
            text = figure.amount
        else:
            text = rounded(figure.value / figure.inputs[0].scale, 0)
        first = (
            f"on the figures first published: {figure.original.amount}" if figure.original else ""
        )
        return f"{text} ({first})" if first else text
    remarks = [f"restated, first published as {figure.first_printed}"] * bool(figure.first_printed)
    remarks += ["no sum checks this figure"] * (figure.status == "unchecked")
    printed = figure.printed.rstrip(",.")  # one report has a stray comma
    return f"{printed} ({'; '.join(remarks)})" if remarks else printed


def _moved(row: _Row, period: str) -> str:
    """A change with its sign, and the values it is between if other ones stand in the row."""
    change = row.changes[period]
    if change.unit == "percent":
        text = f"{_signed(change.growth * 100, 1)} percentage points"
    elif change.unit == "times":
        text = _signed(change.growth, 2)
    else:
        text = _signed(change.growth / inputs(change.new)[0].scale, 0)
    if change.share is not None:
        text += f" ({_signed(change.share * 100, 1)}%)"
    for word, end in (("from", change.old), ("to", change.new)):
        if end.value != row.latest(end.year).value:
            text += f", {word} {end.printed if isinstance(end, Fact) else end.amount}"
    return text


def _signed(value: Decimal, places: int) -> str:
    """Without a sign if nothing is left after rounding: it would say "rose" of a fall."""
    text = rounded(value, places, "+")
    return text if text.strip("+-0.") else text.lstrip("+-")


def _places(row: _Row) -> str:
    """Where the line stands for each year, and where another value was published first."""
    places: dict[str, list[str]] = {}
    for year, versions in sorted(row.versions.items()):
        latest = row.latest(year)
        first = [figure for figure in versions.values() if figure.value != latest.value]
        if isinstance(latest, Calculation) and latest.original:
            first = [latest.original]
        places.setdefault(source(inputs(latest)), []).append(str(year))
        for figure in first:
            places.setdefault(source(inputs(figure)), []).append(f"{year} as first published")
    return "; ".join(
        f"{place} ({', '.join(years)})" if len(places) > 1 else place
        for place, years in sorted(places.items())
    )


def _printed_name(row: _Row) -> str:
    """The name of the line, and how the report prints it if that is something else."""
    figures = [row.latest(year) for year in row.versions]
    own = name(figures[0])
    labels = dict.fromkeys(figure.label for figure in figures if isinstance(figure, Fact))
    printed = [label for label in labels if label.casefold() != own.casefold()]
    return f"{own} (printed as {' / '.join(printed)})" if printed else own


def notes(figures: Sequence[Figure]) -> Iterator[str]:
    """Sentences to put below the answer: definitions, the lines behind a change, remarks.

    One sentence holds all remarks about the lines of a company: five of them hid the answer.
    """
    results = [figure for figure in figures if isinstance(figure, Calculation)]
    for figure in figures:
        ratio = figure.new if isinstance(figure, Change) else figure
        if isinstance(ratio, Calculation) and not ratio.signs:
            yield f"{ratio.label[0].upper()}{ratio.label[1:]} = {ratio.formula}."
        if isinstance(figure, Change) and figure.parts:
            yield _effects(figure)
    if any(isinstance(figure, Change) and _looks_wrong(figure) for figure in figures):
        yield (
            "The change is worked out from the exact values, so it can differ in the last digit"
            " from the difference of the rounded ones."
        )
    for result in results:  # the lines of a calculation of the user stand nowhere else
        if result.signs or len(results) <= SHOWN:
            yield _worked_out(result)
    yield from drawn(fact for figure in figures for fact in inputs(figure))


def drawn(facts: Iterable[Fact]) -> Iterator[str]:
    """What each company has in its lines, one sentence for each company."""
    remarks: dict[str, dict[str, dict[str, None]]] = {}
    for fact in facts:
        if fact.item and fact.remark:
            same = remarks.setdefault(fact.company, {}).setdefault(fact.remark, {})
            same[words(fact.item)] = None
    for company, found in remarks.items():
        texts = [f"{_names([*items])} ({remark})" for remark, items in found.items()]
        yield f"How {company} draws these lines: {'; '.join(texts)}."


def _looks_wrong(change: Change) -> bool:
    """Say whether a reader who subtracts the two values shown gets another change."""
    places = {"percent": 3, "times": 2}.get(change.unit)
    if places is None:
        return False  # amounts are shown as they are printed
    old, new, moved = (
        Decimal(rounded(value, places).replace(",", ""))
        for value in (change.old.value, change.new.value, change.value)
    )
    return new - old != moved


def _worked_out(result: Calculation) -> str:
    """The values that went into a result, each with its page."""
    many = len({(fact.company, fact.year) for fact in result.inputs}) > 1
    parts = []
    amounts = [abs(f.value) if f.item in PAYMENTS else f.value for f in result.inputs]
    if result.signs:
        amounts = counted(result.inputs, result.signs)
    for fact, value in zip(result.inputs, amounts, strict=True):
        owner = f"{fact.company} {fact.year}, " if many else ""
        first = f", restated, first published as {fact.first_printed}" if fact.first_printed else ""
        where = f"PDF page {fact.page_pdf}{first}"
        parts.append(f"{owner}{fact.line or fact.label} {money(value, fact)} ({where})")
    what = "" if result.signs else f"{result.label}, "
    return f"{result.company}, {what}{result.year}, worked out from: {'; '.join(parts)}."


def inputs(figure: Figure) -> tuple[Fact, ...]:
    """The printed figures behind a figure."""
    if isinstance(figure, Calculation):
        return figure.inputs
    if isinstance(figure, Change):
        return inputs(figure.old) + inputs(figure.new)
    return (figure,)


def behind(figures: Iterable[Figure]) -> list[Fact]:
    """Every printed figure behind some figures once, also what an answer only mentions.

    That is a value from before a company changed it, and the lines that moved a result.
    """
    found: dict[str, Fact] = {}

    def add(figure: Figure) -> None:
        match figure:
            case Fact():
                if figure.first_printed or figure.id not in found:
                    found[figure.id] = figure
            case Calculation():
                for one in (*figure.inputs, *(figure.original.inputs if figure.original else ())):
                    add(one)
            case Change():
                for end in (figure.old, figure.new):
                    add(end)
                for part in figure.parts:
                    add(part.old)
                    add(part.new)

    for figure in figures:
        add(figure)
    return list(found.values())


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


def source(facts: Iterable[Fact]) -> str:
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
