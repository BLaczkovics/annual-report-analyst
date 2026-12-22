"""Downloads the spreadsheet with all companies from the page, and says what is in it.

uv run --no-project --with playwright --with openpyxl python docs/evidence/T35/download.py

Whether every value and formula is right is checked in tests/unit/test_comparison.py.
"""

import sys
from collections import Counter
from pathlib import Path

import openpyxl
from playwright.sync_api import sync_playwright

PAGE = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8501"
FILE = Path(__file__).with_name("all-figures.xlsx")

with sync_playwright() as playwright:
    browser = playwright.chromium.launch()
    page = browser.new_page()
    page.goto(PAGE)
    button = page.get_by_role("button", name="Download all figures as a spreadsheet")
    with page.expect_download() as download:
        button.click()
    download.value.save_as(FILE)
    browser.close()

book, values = openpyxl.load_workbook(FILE), openpyxl.load_workbook(FILE, data_only=True)
sheet, shown = book["Comparison"], values["Comparison"]
found: Counter[str] = Counter()
for row in sheet.iter_rows():
    for cell in row:
        if cell.data_type == "f":
            found["formulas"] += 1
            found["formulas with a stored result"] += shown[cell.coordinate].value is not None
        elif cell.data_type == "n" and cell.value is not None and cell.hyperlink:
            found["printed figures with a link to their page"] += 1
print(f"{FILE.name}: {', '.join(book.sheetnames)}")
print("\n".join(f"{number} {what}" for what, number in found.items()))
for name in ("Total assets", "Net debt", "Net debt to EBITDA"):
    line = next(row for row in shown.iter_rows(values_only=True) if row[0] == name)
    print(name, *(round(value, 2) for value in line[2:8]), sep=" | ")
sys.exit(not found["formulas"] or found["formulas"] != found["formulas with a stored result"])
