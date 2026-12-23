"""An answer as a spreadsheet: every printed figure with its source, and results as formulas."""

import re
from collections.abc import Callable, Sequence
from decimal import Decimal
from io import BytesIO
from typing import Any

import xlsxwriter
from xlsxwriter.utility import xl_rowcol_to_cell

from analyst.cite import behind
from analyst.ratios import RATIOS, counted, words
from analyst.types import SCALE_NAMES, Answer, Calculation, Change, Fact, Finding, Item

_WIDTHS = {"Line as printed": 44, "Sentence": 60, "Words of the report": 60, "Report": 24}
_BY_NAME = {words(name): definition for name, definition in RATIOS.items()}
_UNITS = {"percent": "%", "times": "times"}
NUMBERS = {
    "money": "#,##0",
    "exact": "#,##0.00",
    "%": "0.0%",
    "times": "0.00",
    "percentage points": "0.0",
}
_LINK = re.compile(r"(?<!\\)\[((?:\\.|[^\]\\])+)\]\(([^)\s]+)\)")  # in markdown


def workbook(question: str, answer: Answer) -> bytes:
    def write(book: Any) -> None:
        writer = Writer(book)
        writer.write_front(question, answer)
        writer.write_sheets(answer)

    return saved(write)


def saved(write: Callable[[Any], None]) -> bytes:
    """The file with what is written into the book."""
    buffer = BytesIO()
    # Text of a report that begins with "=" must not become a formula.
    book = xlsxwriter.Workbook(buffer, {"in_memory": True, "strings_to_formulas": False})
    write(book)
    book.close()
    return buffer.getvalue()


def write_sheets(book: Any, answer: Answer) -> None:
    """The sheets behind the first one. The book can also be one that is shown on the page."""
    Writer(book).write_sheets(answer)


class Writer:
    def __init__(self, book: Any) -> None:
        self._book = book
        self._bold = book.add_format({"bold": True, "bottom": 1})
        self.wrap = book.add_format({"text_wrap": True, "valign": "top"})
        self._bold_right = book.add_format({"bold": True, "bottom": 1, "align": "right"})
        self._wrap_right = book.add_format({"text_wrap": True, "valign": "top", "align": "right"})
        self._formats = {
            name: book.add_format({"num_format": look}) for name, look in NUMBERS.items()
        }
        self.cells: dict[str, str] = {}  # where each printed figure stands, by its id

    def write_front(self, question: str, answer: Answer) -> None:
        """The answer with a row for each paragraph, and its tables as cells.

        Their figures stay as the answer writes them, with remarks. The next sheet has the numbers.
        """
        front = self._book.add_worksheet("Answer")
        front.ignore_errors({"number_stored_as_text": "A1:XFD1048576"})
        front.set_column(0, 0, 12)
        front.set_column(1, 1, 80)
        front.set_column(2, 9, 20)
        front.write_string("A1", "Question", self.wrap)
        front.write_string("B1", question, self.wrap)
        front.write_string("A2", "Answer", self.wrap)
        row = 1
        for block in answer.text.split("\n\n"):
            lines = block.splitlines()
            if len(lines) > 1 and lines[1].startswith("|--"):
                row = max(row, 2)  # not beside the word "Answer"
                self._table(front, row, lines)
                lines.pop(1)  # is no row of the file
            else:
                for number, line in enumerate(lines, row):
                    front.write_string(number, 1, _readable(line), self.wrap)
            row += len(lines) + 1

    def _table(self, front: Any, first: int, lines: Sequence[str]) -> None:
        head, marks, *rest = [
            re.split(r"(?<!\\)\|", line.removeprefix("|").removesuffix("|")) for line in lines
        ]
        right = {column for column, mark in enumerate(marks) if mark.endswith(":")}
        for row, cells in enumerate([head, *rest], first):
            for column, cell in enumerate(cells):
                bold, wrap = self._bold, self.wrap
                if column in right:
                    bold, wrap = self._bold_right, self._wrap_right
                look = wrap if row > first else bold
                front.write_string(row, column, _readable(cell.strip()), look)

    def write_sheets(self, answer: Answer) -> None:
        if facts := behind(answer.figures):
            self.figures(facts)
        results = [figure for figure in answer.figures if not isinstance(figure, Fact)]
        if results:
            self._calculations(results)
        if changes := [figure for figure in results if isinstance(figure, Change) and figure.parts]:
            self._lines(changes)
        if answer.findings:
            self._quotes(answer.findings)

    def sheet(self, name: str, columns: Sequence[str]) -> Any:
        sheet = self._book.add_worksheet(name)
        for number, column in enumerate(columns):
            sheet.write_string(0, number, column, self._bold)
            sheet.set_column(number, number, _WIDTHS.get(column, max(12, len(column) + 2)))
        sheet.freeze_panes(1, 0)
        return sheet

    def figures(
        self, facts: Sequence[Fact], name: str = "Figures", lines: Sequence[str] = ()
    ) -> Any:
        """Every figure with its source. Lines are names of the app, for a sheet that uses them."""
        columns = [
            "Company", "Line as printed", "Year", "Value", "Unit", "Report", "PDF page", "Status",
            "First published as", "Link",
        ]  # fmt: skip
        sheet = self.sheet(name, ["Line", *columns] if lines else columns)
        first = 1 if lines else 0
        for row, line in enumerate(lines, 1):
            sheet.write_string(row, 0, line)
        for row, fact in enumerate(facts, 1):
            sheet.write_string(row, first, fact.company)
            sheet.write_string(row, first + 1, fact.label)
            sheet.write_number(row, first + 2, fact.year)
            exact = self._formats["money" if fact.scale > 1 else "exact"]
            sheet.write_number(row, first + 3, fact.value / fact.scale, exact)
            sheet.write_string(row, first + 4, _unit(fact))
            sheet.write_string(row, first + 5, fact.report)
            sheet.write_number(row, first + 6, fact.page_pdf)
            sheet.write_string(row, first + 7, fact.status)
            sheet.write_string(row, first + 8, _first(fact))
            sheet.write_url(row, first + 9, fact.link, string="open the page")
            self.cells[fact.id] = f"{name}!{xl_rowcol_to_cell(row, first + 3)}"
        return sheet

    def _calculations(self, results: Sequence[Calculation | Change]) -> None:
        columns = ["Company", "Result of", "Year", "Result", "Unit", "In percent"]
        sheet = self.sheet("Calculations", [*columns, "Formula in words"])
        row = 0

        done: dict[Calculation, str] = {}  # a ratio can be the end of two changes
        ends = [end for r in results for end in ((r.old, r.new) if isinstance(r, Change) else (r,))]
        firsts = [end.original for end in ends if isinstance(end, Calculation) and end.original]

        def write(
            result: Calculation | Change, what: str, formula: str, value: Decimal, unit: str
        ) -> str:
            nonlocal row
            row += 1
            ratio = result.new if isinstance(result, Change) else result
            scale = scale_of(ratio)
            style = self._formats.get(unit, self._formats["money" if scale > 1 else "exact"])
            sheet.write_string(row, 0, result.company)
            sheet.write_string(row, 1, what)
            sheet.write_string(row, 2, str(result.year))
            sheet.write_formula(row, 3, f"={formula}", style, float(value / scale))
            sheet.write_string(row, 4, unit)
            if isinstance(ratio, Calculation):
                sheet.write_string(row, 6, ratio.formula)
            return f"D{row + 1}"

        def cell(figure: Fact | Calculation) -> str:
            if isinstance(figure, Fact):
                return self.cells[figure.id]
            if figure not in done:
                now = figure.model_copy(update={"original": None})
                for one in (now, figure.original):
                    if one and one not in done:
                        remark = ", on the figures first published" if one in firsts else ""
                        what, formula = f"{one.label}{remark}", self.formula(one)
                        done[one] = write(one, what, formula, one.value, unit_of(one))
                done[figure] = done[now]
            return done[figure]

        for result in results:
            if isinstance(result, Calculation):
                cell(result)
                continue
            old, new = cell(result.old), cell(result.new)
            unit, value, formula = unit_of(result.new), result.growth, f"{new}-{old}"
            if value != result.value:  # payments are printed as negative amounts
                formula = f"ABS({new})-ABS({old})"
            if unit == "%":
                unit, value, formula = "percentage points", value * 100, f"({formula})*100"
            write(result, f"change in {result.new.label}", formula, value, unit)
            if result.share is not None:
                share = f"=(ABS({new})-ABS({old}))/ABS({old})"
                sheet.write_formula(row, 5, share, self._formats["%"], float(result.share))

    def formula(self, calculation: Calculation) -> str:
        base = calculation.inputs[0].scale
        if calculation.signs:
            return self._own_formula(calculation, base)
        definition = _BY_NAME[calculation.label]
        cells: dict[Item, str] = {}
        for item, fact in zip(definition.inputs, calculation.inputs, strict=True):
            factor = f"*{fact.scale}/{base}" if fact.scale != base else ""
            cells[item] = self.cells[fact.id] + factor
        return definition.spreadsheet(cells)

    def _own_formula(self, calculation: Calculation, base: int) -> str:
        """The formula of a calculation that the question describes itself."""
        top, bottom = "", ""
        amounts = counted(calculation.inputs, calculation.signs)
        for sign, fact, value in zip(calculation.signs, calculation.inputs, amounts, strict=True):
            cell = self.cells[fact.id] + (f"*{fact.scale}/{base}" if fact.scale != base else "")
            if value != fact.value:  # a payment that is printed as an outflow
                cell = f"ABS({cell})" if fact.value < 0 else f"(-{cell})"
            if sign in ("/", "/-"):
                bottom += f"{'+' if sign == '/' else '-'}{cell}" if bottom else cell
            else:
                top += f"{sign}{cell}" if top else cell
        return f"({top})/({bottom})" if bottom else top

    def _lines(self, changes: Sequence[Change]) -> None:
        columns = ["Company", "Change in", "Years", "Line as printed", "Before", "After", "Effect"]
        sheet = self.sheet("Lines behind a change", [*columns, "Unit"])
        parts = [(change, part) for change in changes for part in change.parts]
        for row, (change, part) in enumerate(parts, 1):
            scale = part.new.scale
            before, after = (self.cells[fact.id] for fact in (part.old, part.new))
            texts = (change.company, change.new.label, change.year, part.new.label)
            for column, text in enumerate(texts):
                sheet.write_string(row, column, text)
            style = self._formats["money" if scale > 1 else "exact"]
            sheet.write_formula(row, 4, f"={before}", style, float(part.old.value / scale))
            sheet.write_formula(row, 5, f"={after}", style, float(part.new.value / scale))
            line = row + 1
            rises = part.effect == part.new.value - part.old.value
            formula = f"=F{line}-E{line}" if rises else f"=E{line}-F{line}"
            sheet.write_formula(row, 6, formula, style, float(part.effect / scale))
            sheet.write_string(row, 7, _unit(part.new))

    def _quotes(self, findings: Sequence[Finding]) -> None:
        columns = ["Company", "Sentence", "Words of the report", "Report", "PDF page", "Status"]
        sheet = self.sheet("Quotes", [*columns, "Link"])
        for row, finding in enumerate(findings, 1):
            passage = finding.passage
            sheet.write_string(row, 0, passage.company, self.wrap)
            sheet.write_string(row, 1, finding.sentence, self.wrap)
            sheet.write_string(row, 2, finding.quote, self.wrap)
            sheet.write_string(row, 3, passage.report, self.wrap)
            sheet.write_number(row, 4, passage.page_pdf, self.wrap)
            sheet.write_string(row, 5, "not checked by sums", self.wrap)
            sheet.write_url(row, 6, passage.link, string="open the page")


def _readable(markdown: str) -> str:
    """A line of an answer without the signs of markdown."""
    text = _LINK.sub(r"\1 (\2)", markdown)
    if text.startswith("- "):
        text = f"\N{BULLET} {text[2:]}"
    return re.sub(r"\\(.)", r"\1", text)


def _first(fact: Fact) -> str:
    """What the company published first for this year, if it changed the figure later."""
    if fact.first_printed:
        return fact.first_printed
    if fact.status != "restated":
        return ""
    if fact.report.endswith(str(fact.year)):  # each report has its own year and the one before
        return "this value, changed in the next report"
    return "another value, in the report before"


def _unit(fact: Fact) -> str:
    return f"{fact.currency}{SCALE_NAMES[fact.scale]}"


def unit_of(figure: Fact | Calculation) -> str:
    if isinstance(figure, Fact):
        return _unit(figure)
    return _unit(figure.inputs[0]) if figure.unit == "money" else _UNITS[figure.unit]


def scale_of(figure: Fact | Calculation) -> int:
    """What a value in full units is divided by."""
    if isinstance(figure, Fact):
        return figure.scale
    return figure.inputs[0].scale if figure.unit == "money" else 1
