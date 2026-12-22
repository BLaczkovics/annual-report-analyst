"""The downloaded spreadsheet is opened again, and its formulas are worked out."""

import ast
import operator
import re
from collections.abc import Callable
from io import BytesIO
from pathlib import Path
from typing import Any

import openpyxl
import pytest

from analyst.compose import about_figures, below
from analyst.ratios import RATIOS, Ratio
from analyst.store import Store
from analyst.tools import compute_ratio, explain_change, lookup_fact
from analyst.types import Answer, Figure, Finding, Passage
from analyst.workbook import workbook

STORE = Store(Path(__file__).parents[2] / "data" / "analyst.duckdb")
OPERATORS: dict[type, Callable[..., Any]] = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.USub: operator.neg,
}
QUESTION = "=1+1, what is it?"  # must stay text
YEARS = [2023, 2024, 2025]


def opened(answer: Answer) -> openpyxl.Workbook:
    return openpyxl.load_workbook(BytesIO(workbook(QUESTION, answer)))


def result(book: openpyxl.Workbook, sheet: str, cell: str) -> Any:
    """Work out a cell from the printed figures, without the results stored beside formulas."""
    value = book[sheet][cell].value
    if not (isinstance(value, str) and value.startswith("=")):
        return value

    def work_out(node: ast.AST) -> Any:
        match node:
            case ast.Expression():
                return work_out(node.body)
            case ast.Constant():
                return node.value
            case ast.Name():
                return result(book, *names[node.id])
            case ast.UnaryOp():
                return OPERATORS[type(node.op)](work_out(node.operand))
            case ast.BinOp():
                return OPERATORS[type(node.op)](work_out(node.left), work_out(node.right))
            case ast.Call(func=ast.Name(id="ABS"), args=[inner]):
                return abs(work_out(inner))
        raise AssertionError(ast.dump(node))

    names: dict[str, tuple[str, str]] = {}

    def name(match: re.Match[str]) -> str:
        names[key := f"cell_{len(names)}"] = (match["sheet"] or sheet, match["cell"])
        return key

    text = re.sub(r"(?:'?(?P<sheet>[A-Z][a-z ]+)'?!)?(?P<cell>\b[A-Z]\d+\b)", name, value[1:])
    return work_out(ast.parse(text, mode="eval"))


def rows(book: openpyxl.Workbook, sheet: str) -> list[dict[str, Any]]:
    head, *found = book[sheet].iter_rows()
    return [
        {
            str(top.value): result(book, sheet, cell.coordinate)
            for top, cell in zip(head, row, strict=True)
        }
        for row in found
    ]


@pytest.mark.req("UI-6")
def test_figure_comes_with_company_year_page_and_status() -> None:
    facts = lookup_fact(STORE, "MOL", "total_assets", [2025]).facts
    book = opened(Answer(text="MOL's total assets \\*", figures=[*facts]))
    (row,) = rows(book, "Figures")
    assert row["Company"] == "MOL"
    assert row["Line as printed"] == "Total assets"
    assert (row["Year"], row["Value"], row["Unit"]) == (2025, 8193438, "HUF million")
    assert (row["Report"], row["PDF page"]) == ("MOL annual report 2025", 199)
    assert row["Status"] == "validated"
    link = book["Figures"]["J2"].hyperlink
    assert link.target.startswith("https://www.bse.hu/")
    assert link.location == "page=199"
    assert book["Answer"]["B1"].value == QUESTION
    assert book["Answer"]["B1"].data_type == "s"
    assert book["Answer"]["B2"].value == "MOL's total assets *"
    assert book.sheetnames == ["Answer", "Figures"]


@pytest.mark.req("UI-6", "TL-2")
@pytest.mark.parametrize("name", RATIOS)
@pytest.mark.parametrize("company", ["MOL", "MVM"])
def test_formula_gives_the_same_ratio(name: Ratio, company: str) -> None:
    calculations = compute_ratio(STORE, company, name, [2024, 2025]).calculations
    book = opened(Answer(text="", figures=[*calculations]))
    found = rows(book, "Calculations")
    first = [row for row in found if "first published" in row["Result of"]]
    found = [row for row in found if row not in first]
    assert len(first) == sum(calculation.original is not None for calculation in calculations)
    assert len(found) == len(calculations) == 2
    for row, calculation in zip(found, calculations, strict=True):
        scale = calculation.inputs[0].scale if calculation.unit == "money" else 1
        assert row["Result"] == pytest.approx(float(calculation.value) / scale)
        assert row["Formula in words"] == calculation.formula
    values = openpyxl.load_workbook(
        BytesIO(workbook("", Answer(text="", figures=[*calculations]))), data_only=True
    )
    assert values["Calculations"]["D2"].value == pytest.approx(found[0]["Result"])


@pytest.mark.req("UI-6")
@pytest.mark.parametrize(
    ("company", "name"),
    [
        ("MOL", "operating_profit"),
        ("MVM", "net_debt"),
        ("MOL", "current_ratio"),
        ("MOL", "free_cash_flow"),
        ("MOL", "dividends_paid"),
        ("MVM", "effective_tax_rate"),
        ("MOL", "operating_margin"),
        ("MVM", "capital_expenditure"),
        ("MOL", "interest_paid"),
        ("MOL", "income_tax_paid"),
    ],
)
def test_change_and_the_lines_behind_it_are_formulas(company: str, name: Any) -> None:
    (change,) = explain_change(STORE, company, name, [2024, 2025]).changes
    book = opened(Answer(text="", figures=[change]))
    scale = STORE_SCALE if change.unit == "money" else 1
    row = rows(book, "Calculations")[-1]
    said = change.amount.split(" (")[0]  # as the answer writes it, without a sign
    if change.unit == "percent":
        assert row["Unit"] == "percentage points"
        assert f"{abs(row['Result']):.1f} percentage points" == said
        assert book["Calculations"].cell(len(book["Calculations"]["D"]), 4).number_format == "0.0"
    elif change.unit == "money":
        assert f"HUF {abs(row['Result']):,.0f} million" == said.lstrip("+-").replace("-", "")
    if change.direction:
        assert (row["Result"] > 0) == (change.direction == "up")
    if change.share is not None:
        assert (row["Result"] > 0) == (row["In percent"] > 0)
        assert row["In percent"] == pytest.approx(float(change.share))
    else:
        assert row["In percent"] is None
    if change.parts:
        effects = [line["Effect"] for line in rows(book, "Lines behind a change")]
        assert effects == pytest.approx([float(part.effect) / scale for part in change.parts])
        assert sum(effects) == pytest.approx(row["Result"])
    figures = rows(book, "Figures")
    assert len({tuple(figure.items()) for figure in figures}) == len(figures)


STORE_SCALE = 10**6


@pytest.mark.req("UI-6", "UI-9")
def test_quotes_are_marked_as_not_checked() -> None:
    passage = Passage(
        id="p", company="MOL", report="MOL annual report 2025", year=2025, kind="notes",
        section="Risks", text="Oil fell.", page_pdf=7, page_printed=7, score=0.5,
        url="https://example.org/a.pdf",
    )  # fmt: skip
    finding = Finding(passage=passage, quote="Oil fell.", sentence="The price of oil fell.")
    (row,) = rows(opened(Answer(text="", findings=[finding])), "Quotes")
    assert row["Words of the report"] == "Oil fell."
    assert row["Status"] == "not checked by sums"
    assert row["PDF page"] == 7


@pytest.mark.req("UI-6")
def test_ratio_on_the_figures_first_published_is_a_formula_too() -> None:
    calculations = compute_ratio(STORE, "MVM", "current_ratio", [2024]).calculations
    book = opened(Answer(text="", figures=[*calculations]))
    now, first = rows(book, "Calculations")
    assert now["Result"] == pytest.approx(1.1686, abs=1e-4)
    assert first["Result"] == pytest.approx(1.1468, abs=1e-4)
    assert first["Result of"] == "current ratio, on the figures first published"
    figures = {(row["Report"], row["Value"]): row for row in rows(book, "Figures")}
    assert len(figures) == 4
    changed = figures["MVM annual report 2025", 2137258]
    assert (changed["Status"], changed["First published as"]) == ("restated", "2,408,321")
    old = figures["MVM annual report 2024", 2408321]
    assert old["First published as"] == "this value, changed in the next report"


@pytest.mark.req("UI-6")
def test_line_of_a_change_says_which_value_is_the_corrected_one() -> None:
    changes = explain_change(STORE, "MVM", "current_assets", [2023, 2024, 2025]).changes
    book = opened(Answer(text="", figures=[*changes]))
    found = {
        row["Report"]: row
        for row in rows(book, "Figures")
        if row["Line as printed"].startswith("Other non-financial assets") and row["Year"] == 2024
    }
    first, later = found["MVM annual report 2024"], found["MVM annual report 2025"]
    assert first["First published as"] == "this value, changed in the next report"
    assert later["First published as"] == "another value, in the report before"


@pytest.mark.req("UI-6")
def test_ratio_in_two_changes_is_calculated_once() -> None:
    changes = explain_change(STORE, "MOL", "operating_margin", [2023, 2024, 2025]).changes
    found = rows(opened(Answer(text="", figures=[*changes])), "Calculations")
    ratios = [row["Year"] for row in found if row["Result of"] == "operating margin"]
    assert len(ratios) == len({*ratios}) + 1, "2024 is in two reports"


@pytest.mark.req("UI-6")
@pytest.mark.parametrize("name", RATIOS)
def test_two_results_for_one_year_have_different_names(name: Ratio) -> None:
    changes = explain_change(STORE, "MVM", name, [2023, 2024, 2025]).changes
    found = rows(opened(Answer(text="", figures=[*changes])), "Calculations")
    results: dict[tuple[str, str], set[str]] = {}
    for row in found:
        results.setdefault((row["Result of"], row["Year"]), set()).add(f"{row['Result']:.6f}")
    assert all(len(values) == 1 for values in results.values()), results


def front(text: str) -> list[list[Any]]:
    """The cells of the first sheet below the question."""
    rows = opened(Answer(text=text))["Answer"].iter_rows(min_row=2, values_only=True)
    return [[value for value in row if value is not None] for row in rows]


@pytest.mark.req("UI-6")
def test_table_of_an_answer_is_a_table_in_the_file() -> None:
    items = ("total_assets", "equity", "cash")
    figures: list[Figure] = [
        *(f for c in STORE.companies for i in items for f in lookup_fact(STORE, c, i, YEARS).facts),
        *explain_change(STORE, "MOL", "cash", YEARS).changes,
    ]
    text = "\n\n".join([*about_figures(QUESTION, figures, [], None), *below(figures)])
    assert "|---|" in text
    cells = front(text)
    assert not [cell for row in cells for cell in row if "|" in cell or "\\" in cell]
    start = cells.index(["Company", "Figure", "2023", "2024", "2025"])
    assert cells[start + 1] == [
        "MOL", "total assets, HUF million", "7,703,125", "8,474,001", "8,193,438",
    ]  # fmt: skip
    assert cells[start + 4][3] == "5,704,646 (restated, first published as 5,975,709)"
    assert ["Company", "Change in", "2023 to 2024", "2023 to 2025", "2024 to 2025"] in cells
    assert ["Sources:"] in cells
    (source,) = [row for row in cells if row and row[0].startswith("\N{BULLET} MOL, total assets")]
    assert "PDF page 53 (2023)" in source[0]


@pytest.mark.req("UI-6")
def test_text_of_an_answer_has_no_signs_of_markdown() -> None:
    text = (
        "Costs \\*rose\\* by 5\\|6.\n\n- See [page 7 \\[a\\]](https://example.org/a.pdf#page=7)."
        "\n- \\[not a link\\](x)\n\n| Company | Line |\n|---|--:|\n| MOL | Trade\\|other |"
    )
    assert [row for row in front(text) if row] == [
        ["Answer", "Costs *rose* by 5|6."],
        ["\N{BULLET} See page 7 [a] (https://example.org/a.pdf#page=7)."],
        ["\N{BULLET} [not a link](x)"],
        ["Company", "Line"],
        ["MOL", "Trade|other"],
    ]


@pytest.mark.req("UI-6")
def test_answer_that_begins_with_a_table_keeps_its_first_column() -> None:
    assert front("| Company | Figure |\n|---|---|\n| MOL | cash |") == [
        ["Answer"],
        ["Company", "Figure"],
        ["MOL", "cash"],
    ]
