"""All figures of all companies side by side in one spreadsheet, made without a model."""

from collections.abc import Iterator, Mapping, Sequence
from functools import cache
from typing import Any, get_args

import streamlit as st
from xlsxwriter.utility import xl_rowcol_to_cell

from analyst.cite import drawn
from analyst.ratios import RATIOS, words
from analyst.store import Store
from analyst.tools import compute_ratio, lookup_fact
from analyst.types import Calculation, Fact, Item, StepResult
from analyst.workbook import NUMBERS, Writer, saved, scale_of, unit_of

_STATEMENTS = ("Balance sheet", "Income statement", "Cash flow statement")
_FIRST = 2  # column with figures; the name and the unit stand before it
# Blue for what is typed in and black for formulas is what analysts are used to.
_PRINTED = {"font_color": "#0000FF"}
_CHANGED = {"bg_color": "#FFF2CC"}
_EMPTY = {"bg_color": "#D9D9D9"}
_LEGEND = (
    "Blue: as printed, click for its page. Black: formula. Yellow: changed in a later report."
    " Grey: no figure, reason in the last column."
)
_READING = {
    "Two reports print one year": (
        "The later report counts. A ratio takes all its lines from one report. If that is an"
        " older one, its formula refers to the sheet Sources."
    ),
    "Payments": "Reports print them as negative amounts. The formulas count the amount, with ABS.",
    "Empty ratio": (
        "There is no ratio if a line is missing, is not checked or failed its checks, or if what"
        " it is divided by is not above zero."
    ),
    "Ratios elsewhere": (
        "Companies define some ratios differently. Compare the formulas before the results."
    ),
    "validated": "At least one sum of the report covers the figure, and all of them are right.",
    "restated": "The same, but two reports give different values for that year.",
    "unchecked": "No sum of the report covers the figure.",
}


_WRITTEN = {  # as a statement has it
    "property plant equipment": "property, plant and equipment",
    "non current": "non-current",
    "long term": "long-term",
    "short term": "short-term",
}


def offer_all_figures(store: Store, below_answers: bool = False) -> None:
    """The button for the file, which is only made for those who click it."""
    if not below_answers:
        st.markdown(
            "Or take all figures with you, the companies side by side, with ratios as formulas and"
            " a link to the page of every figure:"
        )
    st.download_button(
        "Download all figures as a spreadsheet",
        lambda: comparison(store),
        file_name="all-figures.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        key="all-figures",
        on_click="ignore",
        type="tertiary" if below_answers else "secondary",  # an answer has a button of its own
        icon=":material/download:" if below_answers else None,
    )


@cache
def comparison(store: Store) -> bytes:
    """Made once: the figures do not change while the app runs."""
    return saved(lambda book: _Comparison(book, _Remembering(store)).write())


class _Remembering(Store):
    """Asks the database once for each figure. The ratios need the same lines many times."""

    def __init__(self, store: Store) -> None:
        self.__dict__.update(store.__dict__)
        self._known = cache(store.versions)

    def versions(self, company: str, item: str, year: int) -> list[Fact]:
        return self._known(company, item, year)


Found = Mapping[str, StepResult]  # what a tool says about a line or a ratio, by company


class _Comparison(Writer):
    def __init__(self, book: Any, store: Store) -> None:
        super().__init__(book)
        self._book = book
        self._store = store
        self._columns = [(c, year) for c in store.companies for year in store.figure_years[c]]
        self._widths = dict.fromkeys(self._columns, 12)
        self._unit_width = 14
        self._looks: dict[tuple[object, ...], Any] = {}

    def write(self) -> None:
        store, years = self._store, self._store.figure_years
        lines: dict[Item, Found] = {
            item: {c: lookup_fact(store, c, item, years[c]) for c in store.companies}
            for item in get_args(Item)
        }
        ratios: dict[str, Found] = {
            name: {c: compute_ratio(store, c, name, years[c]) for c in store.companies}
            for name in RATIOS
        }
        order = _in_order(lines, store.companies)
        sheet = self._book.add_worksheet("Comparison")
        self._sources([lines[item] for item in order], [*ratios.values()])
        self._head(sheet)
        row = 4
        for number, statement in enumerate(_STATEMENTS):
            items = [item for item in order if _statement(lines[item]) == number]
            row = self._section(sheet, row, statement, {item: lines[item] for item in items})
        self._section(sheet, row, "Ratios", ratios)
        self._look_of(sheet)
        self._definitions({item: lines[item] for item in order})

    def _sources(self, lines: Sequence[Found], ratios: Sequence[Found]) -> None:
        """Also what only a ratio needs: a figure that a later report has changed."""
        facts = {fact.id: fact for found in lines for one in found.values() for fact in one.facts}
        for found in ratios:
            for ratio in (ratio for one in found.values() for ratio in one.calculations):
                facts |= {fact.id: fact for fact in ratio.inputs if fact.id not in facts}
        names = [title(fact.key) for fact in facts.values()]
        sheet = self.figures([*facts.values()], "Sources", names)
        sheet.set_column(0, 0, 36)
        sheet.set_column(2, 2, 62)
        sheet.autofilter(0, 0, len(facts), 10)

    def _head(self, sheet: Any) -> None:
        companies, years = self._store.companies, self._store.years
        title = f"{', '.join(companies)}: figures of the annual reports, {years[0]} to {years[-1]}"
        sheet.write_string(0, 0, title, self._look({"bold": True, "font_size": 14}))
        sheet.write_string(1, 0, _LEGEND)
        under = {"bold": True, "bottom": 1}
        for column, text in ((0, "Line or ratio"), (1, "Unit"), (self._last, "What to know")):
            sheet.write_string(3, column, text, self._look(under))
        for column, (company, year) in enumerate(self._columns, _FIRST):
            if self._is_first(column):
                sheet.write_string(2, column, company, self._look({"bold": True}, column))
            sheet.write_number(3, column, year, self._look(under, column))

    def _section(self, sheet: Any, row: int, name: str, rows: Mapping[Any, Found]) -> int:
        """Returns the next free row."""
        band = self._look({"bold": True, "bg_color": "#DDEBF7"})
        sheet.write_string(row, 0, name, band)
        for column in range(1, self._last + 1):
            sheet.write_blank(row, column, None, band)
        for number, (line, found) in enumerate(rows.items(), row + 1):
            self._line(sheet, number, line, found)
        return row + len(rows) + 1

    def _line(self, sheet: Any, row: int, name: str, found: Found) -> None:
        given: list[Fact | Calculation] = []
        for result in found.values():
            given += [*result.facts, *result.calculations]
        figures = {(figure.company, figure.year): figure for figure in given}
        unit = _units(given)
        self._unit_width = max(self._unit_width, len(unit) + 2)
        sheet.write_string(row, 0, title(name))
        sheet.write_string(row, 1, unit)
        for column, place in enumerate(self._columns, _FIRST):
            if figure := figures.get(place):
                self._figure(sheet, row, column, figure)
                size = len(f"{figure.value / scale_of(figure):,.0f}")
                self._widths[place] = max(self._widths[place], size + 2)
            else:
                sheet.write_blank(row, column, None, self._look(_EMPTY, column))
        remarks = [text for company, one in found.items() for text in self._remarks(company, one)]
        if remarks:
            text = " ".join(f"{remark.rstrip('.')}." for remark in remarks)
            sheet.write_string(row, self._last, text)

    def _figure(self, sheet: Any, row: int, column: int, figure: Fact | Calculation) -> None:
        scale = scale_of(figure)
        value = float(figure.value / scale)
        number = NUMBERS.get(unit_of(figure), NUMBERS["money" if scale > 1 else "exact"])
        look = {"num_format": number}
        if isinstance(figure, Calculation):
            formula = f"={self.formula(figure)}"
            sheet.write_formula(row, column, formula, self._look(look, column), value)
            return
        look |= _PRINTED | (_CHANGED if figure.first_printed else {})
        tip = f"{figure.report}, PDF page {figure.page_pdf}: {figure.label}"[:255]  # Excel's limit
        sheet.write_url(row, column, figure.link, tip=tip)
        sheet.write_number(row, column, value, self._look(look, column))  # keeps the link
        self.cells[figure.id] = xl_rowcol_to_cell(row, column)

    def _remarks(self, company: str, result: StepResult) -> Iterator[str]:
        """Why a cell is empty, what a line has in it, and what the company changed later."""
        if len(result.missing) == len(self._store.figure_years[company]):
            yield f"{company}: no such line in its statements"
        elif result.missing:
            years = ", ".join(text.rpartition(" ")[2] for text in result.missing)
            yield f"{company} {years}: no such line in its statements"
        yield from result.errors
        for remark in dict.fromkeys(fact.remark for fact in result.facts if fact.remark):
            yield remark if remark.startswith(company) else f"{company}: {remark}"
        if any(fact.status == "unchecked" for fact in result.facts):
            yield f"{company}: no sum in the report checks this line"
        for fact in result.facts:
            if fact.first_printed:
                yield f"{company} {fact.year}: restated, first published as {fact.first_printed}"
        yield from drawn(fact for ratio in result.calculations for fact in ratio.inputs)
        for ratio in result.calculations:
            if ratio.original and ratio.original.amount != ratio.amount:
                first = ratio.original.amount
                yield f"{company} {ratio.year}: {first} on the figures first published"
        yield from result.notes

    def _look_of(self, sheet: Any) -> None:
        sheet.set_column(0, 0, 36)
        sheet.set_column(1, 1, self._unit_width)
        for column, width in enumerate(self._widths.values(), _FIRST):
            sheet.set_column(column, column, width)
        sheet.set_column(self._last, self._last, 100)
        sheet.freeze_panes(4, _FIRST)
        sheet.hide_gridlines(2)
        sheet.set_landscape()
        sheet.set_paper(9)  # A4
        sheet.fit_to_pages(1, 0)
        sheet.repeat_rows(2, 3)

    def _definitions(self, lines: Mapping[Item, Found]) -> None:
        sheet = self.sheet("Definitions", ["About", "Name", "Company", "Meaning"])
        sheet.set_column(1, 1, 36)
        sheet.set_column(3, 3, 100)
        rows = [("This file", name, "", meaning) for name, meaning in _READING.items()]
        for name, ratio in RATIOS.items():
            only = "".join(f", only if {words(item)} is above zero" for item in ratio.above_zero)
            rows.append(("Ratio", title(name), "", f"{ratio.formula}{only}"))
        for item, found in lines.items():
            for company, result in found.items():
                remarks = dict.fromkeys(fact.remark for fact in result.facts if fact.remark)
                rows += [("Line", title(item), company, remark) for remark in remarks if remark]
        for row, texts in enumerate(rows, 1):
            for column, text in enumerate(texts):
                sheet.write_string(row, column, text, self.wrap)

    @property
    def _last(self) -> int:
        return _FIRST + len(self._columns)

    def _is_first(self, column: int) -> bool:
        """Whether a company begins here."""
        place = column - _FIRST
        return place == 0 or self._columns[place][0] != self._columns[place - 1][0]

    def _look(self, look: Mapping[str, object], column: int = 0) -> Any:
        """The format, for a column with figures with a line on the left of each company."""
        if column >= _FIRST and self._is_first(column):
            look = {**look, "left": 1, "left_color": "#808080"}
        key = tuple(sorted(look.items()))
        if key not in self._looks:
            self._looks[key] = self._book.add_format(look)
        return self._looks[key]


def _in_order(lines: Mapping[Item, Found], companies: Sequence[str]) -> list[Item]:
    """As the first company prints them. What only another one has comes behind its neighbour."""
    order: list[Item] = []
    for company in companies:
        own: list[tuple[int, int, Item]] = []
        for item, found in lines.items():
            if facts := found[company].facts:
                row = int(facts[-1].id.split("/")[2])  # the place in the statement
                own.append((_statement(found), row, item))
        before = 0
        for _, _, item in sorted(own):
            if item not in order:
                order.insert(before, item)
            before = order.index(item) + 1
    return order


def _statement(found: Found) -> int:
    """Which of the three it is. Companies call the one with the revenue differently."""
    facts = [fact for result in found.values() for fact in result.facts]
    names = {"balance_sheet": 0, "cash_flow": 2}
    return names.get(facts[0].statement, 1) if facts else -1


def _units(figures: Sequence[Fact | Calculation]) -> str:
    """One unit for the whole line, or the companies behind each one."""
    units: dict[str, dict[str, None]] = {}
    for figure in figures:
        units.setdefault(unit_of(figure), {})[figure.company] = None
    if len(units) == 1:
        return next(iter(units))
    return ", ".join(f"{unit} ({', '.join(companies)})" for unit, companies in units.items())


def title(name: str) -> str:
    text = words(name)
    for plain, written in _WRITTEN.items():
        text = text.replace(plain, written)
    return text[0].upper() + text[1:]
