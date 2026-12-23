"""Asks a question on the running page, like a person would, and takes pictures.

uvx playwright install --with-deps chromium-headless-shell
uv run --with playwright python docs/evidence/AC-01/page.py PICTURE QUESTION [EXPECTED TEXT ...]
"""

import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

PICTURE, QUESTION, EXPECTED = Path(sys.argv[1]), sys.argv[2], sys.argv[3:]

with sync_playwright() as playwright:
    browser = playwright.chromium.launch()
    page = browser.new_page(viewport={"width": 1100, "height": 1000})
    page.goto("http://localhost:8501")
    page.get_by_text("Models are loaded on the GPU").wait_for(timeout=300_000)
    if PICTURE.resolve().parent == Path(__file__).parent:
        page.set_viewport_size({"width": 1100, "height": 1250})  # with everything on it
        page.wait_for_timeout(1000)
        page.screenshot(path=PICTURE.with_name("start.png"))
        page.set_viewport_size({"width": 1100, "height": 1000})
    box = page.get_by_test_id("stChatInputTextArea")
    box.fill(QUESTION)
    box.press("Enter")
    page.get_by_text("Done in").wait_for(timeout=120_000)
    page.get_by_text("Done in").click()  # show the steps
    if (passages := page.get_by_text("Passages for")).count():
        passages.first.click()
    page.get_by_text("See the spreadsheet here").click()
    page.get_by_text("In the file, results are formulas on the figures.").wait_for()
    source = page.get_by_test_id("stExpander").last
    source.locator("summary").click()
    source.get_by_text("Status:").or_(source.get_by_text("Section:")).first.wait_for()
    with page.expect_download() as download:
        page.get_by_text("Download as a spreadsheet").click()
    download.value.save_as(PICTURE.with_name("answer.xlsx"))
    page.wait_for_timeout(1000)
    height = page.evaluate(
        "Math.max(...[...document.querySelectorAll('*')].map(part => part.scrollHeight))"
    )
    page.set_viewport_size({"width": 1100, "height": height})  # the page scrolls inside itself
    page.wait_for_timeout(1000)
    page.screenshot(path=PICTURE)
    text = page.locator("body").inner_text()
    browser.close()

print(text)
missing = [part for part in EXPECTED if part not in text]
print(f"\nnot on the page: {missing}" if missing else "\neverything expected is on the page")
sys.exit(bool(missing))
