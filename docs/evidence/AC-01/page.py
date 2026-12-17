"""Asks a question on the running page, like a person would, and takes a picture.

    uvx --from playwright==1.* playwright install chromium-headless-shell
    uv run --with playwright python docs/evidence/AC-01/page.py "What were MOL's total assets in 2025?"
"""

import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

QUESTION, EXPECTED = sys.argv[1], sys.argv[2:]
PICTURE = Path(__file__).with_name("page.png")

with sync_playwright() as playwright:
    browser = playwright.chromium.launch()
    page = browser.new_page(viewport={"width": 1000, "height": 900})
    page.goto("http://localhost:8501")
    page.get_by_text("Models are loaded on the GPU").wait_for(timeout=300_000)
    box = page.get_by_test_id("stChatInputTextArea")
    box.fill(QUESTION)
    box.press("Enter")
    page.get_by_text("Done in").wait_for(timeout=120_000)
    page.get_by_text("Done in").click()  # show the steps
    source = page.get_by_test_id("stExpander").last
    source.locator("summary").click()
    page.get_by_text("Status:").wait_for()
    page.wait_for_timeout(1000)
    page.screenshot(path=PICTURE, full_page=True)
    text = page.locator("body").inner_text()
    browser.close()

print(text)
missing = [part for part in EXPECTED if part not in text]
print(f"\nnot on the page: {missing}" if missing else "\neverything expected is on the page")
sys.exit(bool(missing))
