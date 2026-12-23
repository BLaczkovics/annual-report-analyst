"""The spreadsheet on the page: the same sheets, columns and values as in the file."""

from io import BytesIO
from pathlib import Path

import openpyxl
import pytest

from analyst.store import Store
from analyst.tools import compute_ratio, explain_change, lookup_fact
from analyst.types import Answer, Figure, Finding, Passage
from analyst.ui.preview import preview
from analyst.workbook import workbook

STORE = Store(Path(__file__).parents[2] / "data" / "analyst.duckdb")
PASSAGE = Passage(
    id="p1", company="MOL", report="MOL annual report 2025", year=2025, kind="commentary",
    section="Results", text="Costs | taxes *rose*.", page_pdf=9, page_printed=9, score=0.5,
    url="https://example.org/report.pdf",
)  # fmt: skip


def answer() -> Answer:
    figures: list[Figure] = [
        *lookup_fact(STORE, "MOL", "total_assets", [2025]).facts,
        *compute_ratio(STORE, "MVM", "current_ratio", [2023]).calculations,
        *compute_ratio(STORE, "MOL", "operating_margin", [2025]).calculations,
        *explain_change(STORE, "MVM", "ebitda", [2024, 2025]).changes,
    ]
    finding = Finding(passage=PASSAGE, quote="Costs | taxes *rose*.", sentence="Costs rose.")
    return Answer(text="An answer.", figures=figures, findings=[finding])


@pytest.mark.req("UI-6")
def test_page_shows_the_sheets_of_the_file_with_the_same_values() -> None:
    shown = preview(answer())
    book = openpyxl.load_workbook(BytesIO(workbook("", answer())), data_only=True)
    assert [*shown] == [name for name in book.sheetnames if name != "Answer"]
    assert len(shown) == 4
    for name, table in shown.items():
        file = [[*row] for row in book[name].iter_rows()]
        assert table.columns == [str(cell.value) for cell in file[0]]
        for line, printed in zip(table.rows, file[1:], strict=True):
            for text, cell in zip(line, printed, strict=True):
                if isinstance(cell.value, float) and "%" not in text:
                    number = float(text.replace(",", ""))
                    assert number == pytest.approx(cell.value, abs=0.5 if "," in text else 0.05)
                elif cell.value is None:
                    assert text == ""


@pytest.mark.req("UI-6", "UI-7")
def test_numbers_and_links_look_as_in_the_file() -> None:
    shown = preview(answer())
    first = shown["Figures"].rows[0]
    assert first[3:5] == ["8,193,438", "HUF million"]
    assert first[-1].startswith("https://")
    results = {row[1]: row for row in shown["Calculations"].rows}
    assert shown["Figures"].numbers == {"Year", "Value", "PDF page"}
    assert results["current ratio"][3] == "1.21"
    assert results["operating margin"][3].endswith("%")


@pytest.mark.req("UI-6")
def test_answer_without_figures_and_quotes_has_no_sheets() -> None:
    assert preview(Answer(text="I have nothing on that.")) == {}
