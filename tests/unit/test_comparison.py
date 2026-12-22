"""The spreadsheet with all companies is opened again and compared with what the app says."""

import shutil
from collections.abc import Iterator
from io import BytesIO
from pathlib import Path
from typing import Any, get_args

import duckdb
import openpyxl
import pytest

from analyst.ratios import RATIOS
from analyst.store import Store
from analyst.tools import compute_ratio, lookup_fact
from analyst.types import Calculation, Fact, Item, StepResult
from analyst.ui.comparison import comparison, title
from tests.unit.test_workbook import result, rows

DATA = Path(__file__).parents[2] / "data" / "analyst.duckdb"
NEW = "Newco"  # a third company, with everything that the two real ones do not have


@pytest.fixture(scope="module")
def three(tmp_path_factory: pytest.TempPathFactory) -> Store:
    """The database with a company that reports in thousands of euros and prints less."""
    path = tmp_path_factory.mktemp("data") / "three.duckdb"
    shutil.copy(DATA, path)
    with duckdb.connect(str(path)) as db:
        rename = "REPLACE (replace(id, 'mvm-', 'new-') AS id"
        report = "replace(report_id, 'mvm-', 'new-') AS report_id"
        ids = "list_transform(fact_ids, lambda x: replace(x, 'mvm-', 'new-')) AS fact_ids"
        db.execute(
            f"INSERT INTO reports SELECT * {rename}, '{NEW}' AS company,"
            f" replace(title, 'MVM', '{NEW}') AS title) FROM reports WHERE company = 'MVM'"
        )
        db.execute(
            f"INSERT INTO facts SELECT * {rename}, {report}, 'EUR' AS currency, 1000 AS scale,"
            " value / 1000 AS value) FROM facts WHERE report_id LIKE 'mvm-%' AND year > 2023"
        )
        db.execute(
            f"INSERT INTO checks SELECT * {rename}, {report}, {ids}) FROM checks"
            " WHERE report_id LIKE 'mvm-%' AND year > 2023"
        )
        own = "report_id LIKE 'new-%' AND"
        db.execute(f"UPDATE facts SET value = 0 WHERE {own} item = 'revenue' AND year = 2025")
        db.execute(
            f"UPDATE facts SET status = 'failed' WHERE {own} item = 'equity' AND year = 2024"
        )
        db.execute(f"DELETE FROM facts WHERE {own} item = 'interest_paid'")
        # Without this one, a ratio needs a figure that a later report has changed.
        db.execute("DELETE FROM facts WHERE id LIKE 'new-2025/%/2024' AND item = 'inventories'")
    return Store(path)


@pytest.fixture(scope="module", params=["two", "three"])
def store(request: pytest.FixtureRequest, three: Store) -> Store:
    return three if request.param == "three" else Store(DATA)


def opened(store: Store, values: bool = False) -> openpyxl.Workbook:
    return openpyxl.load_workbook(BytesIO(comparison(store)), data_only=values)


def cells(book: openpyxl.Workbook) -> Iterator[tuple[str, str, int, Any]]:
    """The name of the row, company and year of the column, and the cell."""
    sheet: Any = book["Comparison"]
    company, heads = "", list[tuple[int, str, int]]()
    for column in range(3, sheet.max_column):
        company = sheet.cell(3, column).value or company
        heads.append((column, company, sheet.cell(4, column).value))
    for row in range(5, sheet.max_row + 1):
        for column, owner, year in heads:
            if sheet.cell(row, 2).value:  # not the name of a statement
                yield sheet.cell(row, 1).value, owner, year, sheet.cell(row, column)


def remark(book: openpyxl.Workbook, cell: Any) -> str:
    sheet = book["Comparison"]
    return str(sheet.cell(cell.row, sheet.max_column).value)


def app(store: Store, name: str, company: str, year: int) -> StepResult:
    ratios = {title(ratio): ratio for ratio in RATIOS}
    lines = {title(item): item for item in get_args(Item)}
    small = next(key for key in (*ratios, *lines) if key.casefold() == name.casefold())
    if small in ratios:
        return compute_ratio(store, company, ratios[small], [year])
    return lookup_fact(store, company, lines[small], [year])


def printed(figure: Fact | Calculation) -> float:
    """The value in the unit of the report."""
    if isinstance(figure, Fact):
        return float(figure.value / figure.scale)
    return float(figure.value / figure.inputs[0].scale if figure.unit == "money" else figure.value)


@pytest.mark.req("UI-6")
def test_every_line_and_ratio_has_a_column_for_each_company_and_year(store: Store) -> None:
    found = [(name.casefold(), company, year) for name, company, year, _ in cells(opened(store))]
    names = [title(name).casefold() for name in (*get_args(Item), *RATIOS)]
    columns = [(c, year) for c in store.companies for year in store.figure_years[c]]
    assert sorted(found) == sorted((name, *column) for name in names for column in columns)


@pytest.mark.req("UI-6", "UI-7", "TL-1", "TL-2")
def test_every_value_is_the_one_the_app_gives(store: Store) -> None:
    book, values = opened(store), opened(store, values=True)["Comparison"]
    for name, company, year, cell in cells(book):
        found = app(store, name, company, year).figures
        if not found:
            assert cell.value is None, "nothing, and never 0"
            continue
        (figure,) = found
        assert not isinstance(figure, tuple)
        value = printed(figure)  # type: ignore[arg-type]
        assert result(book, "Comparison", cell.coordinate) == pytest.approx(value)
        if isinstance(figure, Fact):
            assert not isinstance(cell.value, str), "a printed figure is a number"
            assert f"{cell.hyperlink.target}#{cell.hyperlink.location}" == figure.link
            assert figure.report in cell.hyperlink.tooltip
        else:
            assert cell.value.startswith("="), "a ratio is a formula"
            assert values[cell.coordinate].value == pytest.approx(value), "for a viewer"


@pytest.mark.req("UI-6", "ING-11")
def test_ratio_says_what_differs_in_the_lines_behind_it(store: Store) -> None:
    sheet = opened(store)["Comparison"]
    remarks = {row[0].value: str(row[-1].value or "") for row in sheet.iter_rows()}
    for name in RATIOS:
        for company in store.companies:
            for ratio in compute_ratio(store, company, name, store.years).calculations:
                for line in ratio.inputs:
                    assert (line.remark or "") in remarks[title(name)], (name, line.key)
    assert "long term debt and short term debt (includes lease" in remarks["Net debt"]


@pytest.mark.req("UI-6")
def test_empty_cell_has_its_reason_in_the_row(three: Store) -> None:
    book = opened(three)
    empty = [one for one in cells(book) if one[-1].value is None]
    for _, company, _, cell in empty:
        assert company in remark(book, cell)
        assert cell.fill.fill_type == "solid", "it can be seen that nothing was forgotten"
    reasons = {name: remark(book, cell) for name, _, _, cell in empty}
    assert "Newco: no such line in its statements" in reasons["Interest paid"]
    assert "did not pass this check" in reasons["Equity"]
    assert "revenue is not above zero" in reasons["Operating margin"]
    assert "not in one report with the rest: interest paid" in reasons["EBITDA to interest paid"]


@pytest.mark.req("UI-6")
def test_unit_is_stated_also_if_the_companies_differ(three: Store) -> None:
    def units(store: Store) -> dict[str, str]:
        sheet = opened(store)["Comparison"]
        return {str(row[0].value): str(row[1].value) for row in sheet.iter_rows(min_row=5)}

    two, own = units(Store(DATA)), units(three)
    assert (two["Total assets"], two["Net debt"]) == ("HUF million", "HUF million")
    assert (two["Earnings per share"], two["Net margin"]) == ("HUF", "%")
    assert own["Total assets"] == "HUF million (MOL, MVM), EUR thousand (Newco)"


@pytest.mark.req("UI-6")
def test_lines_follow_the_statements(store: Store) -> None:
    names = [str(cell.value) for cell in opened(store)["Comparison"]["A"][4:]]
    heads = ["Balance sheet", "Income statement", "Cash flow statement", "Ratios"]
    assert [name for name in names if name in heads] == heads
    places = [names.index(name) for name in ("Inventories", "Total assets", "Equity", "Revenue")]
    assert places == sorted(places)
    assert names.index("Dividends paid") > names.index("Cash flow statement")


@pytest.mark.req("UI-6", "UI-7")
def test_every_figure_has_its_source(store: Store) -> None:
    book = opened(store)
    sources = {
        (row["Line"], row["Company"], row["Year"], row["Value"]): row
        for row in rows(book, "Sources")
    }
    lines = 0
    for name, company, year, cell in cells(book):
        if cell.value is None or str(cell.value).startswith("="):
            continue
        (fact,) = app(store, name, company, year).facts
        row = sources[name, company, year, cell.value]
        assert (row["Line as printed"], row["Report"]) == (fact.label, fact.report)
        assert (row["PDF page"], row["Status"]) == (fact.page_pdf, fact.status)
        assert row["First published as"] == (fact.first_printed or "")
        lines += 1
    links = [cell.hyperlink for cell in book["Sources"]["K"][1:]]
    assert len(links) == len(sources) >= lines
    assert all(link.target and link.location for link in links)


@pytest.mark.req("UI-6", "TL-2")
def test_ratio_on_older_figures_says_so_and_refers_to_them(three: Store) -> None:
    book = opened(three)
    (cell,) = [cell for *where, cell in cells(book) if where == ["Quick ratio", NEW, 2024]]
    assert "Sources!" in cell.value, "the newer figure stands on the first sheet"
    assert "older figures (current assets, current liabilities)" in remark(book, cell)


@pytest.mark.req("UI-6")
def test_changed_figure_is_marked_with_its_first_value(store: Store) -> None:
    book = opened(store)
    (cell,) = [cell for *where, cell in cells(book) if where == ["Total assets", "MVM", 2024]]
    assert "MVM 2024: restated, first published as 5,975,709" in remark(book, cell)
    assert cell.fill.fill_type == "solid"
    assert cell.offset(column=1).fill.fill_type is None


@pytest.mark.req("UI-6")
def test_definitions_have_every_formula_and_remark(store: Store) -> None:
    found = {
        (row["Name"], row["Company"]): str(row["Meaning"])
        for row in rows(opened(store), "Definitions")
    }
    for name, ratio in RATIOS.items():
        text = title(name)
        assert ratio.formula in found[text[0].upper() + text[1:], ""]
    assert "income tax is above zero" in found["Effective tax rate", ""]
    for company in store.companies:
        for item in get_args(Item):
            for fact in lookup_fact(store, company, item, store.years).facts:
                if fact.remark:
                    text = title(item)
                    assert fact.remark in found[text[0].upper() + text[1:], company]


@pytest.mark.req("UI-6")
def test_names_stay_in_sight(store: Store) -> None:
    book = opened(store)
    assert book.sheetnames == ["Comparison", "Sources", "Definitions"]
    assert book["Comparison"].freeze_panes == "C5"
    assert book["Sources"].freeze_panes == "A2"
