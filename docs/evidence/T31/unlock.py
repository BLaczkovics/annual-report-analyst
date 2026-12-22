"""Watch the first page in a browser while the models are downloaded, without ever reloading it.

uv run --no-project --with playwright python docs/evidence/T31/unlock.py
"""

import time
from pathlib import Path

from playwright.sync_api import Error, expect, sync_playwright

HERE = Path(__file__).parent
QUESTION = "What were MOL's total assets in 2025?"

with sync_playwright() as playwright:
    page = playwright.chromium.launch().new_page(viewport={"width": 900, "height": 860})
    for _ in range(3600):
        try:
            page.goto("http://localhost:8501")
            break
        except Error:  # the app is still being built
            time.sleep(1)
    opened = time.monotonic()
    example = page.get_by_role("button", name=QUESTION)
    typed = page.get_by_test_id("stChatInputTextArea")
    expect(page.get_by_text("Waiting for")).to_be_visible(timeout=60_000)
    expect(example).to_be_disabled()
    expect(typed).to_be_disabled()
    print("page opened:", page.get_by_test_id("stAlert").first.inner_text())
    print("the examples and the input are locked")
    page.screenshot(path=HERE / "waiting.png")
    expect(example).to_be_enabled(timeout=7_200_000)
    expect(typed).to_be_enabled()
    print(f"unlocked by itself {time.monotonic() - opened:.0f} s later, without a reload")
    print("the page says:", page.get_by_test_id("stAlert").first.inner_text())
    page.screenshot(path=HERE / "ready.png")
