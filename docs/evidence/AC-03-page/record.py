"""Asks a question on the running page and records what a person sees, as a moving picture.

uvx playwright install --with-deps chromium-headless-shell
uv run --with playwright python docs/evidence/AC-03-page/record.py QUESTION [EXPECTED TEXT ...]
"""

import sys
import time
from io import BytesIO
from itertools import pairwise
from pathlib import Path

from PIL import Image
from playwright.sync_api import Page, sync_playwright

QUESTION, EXPECTED = sys.argv[1], sys.argv[2:]
RECORDING = Path(__file__).with_name("answer.gif")
PAUSE = 450  # milliseconds between two pictures
frames: list[tuple[Image.Image, float]] = []  # each with the time it was taken


def look(page: Page, seconds: float = 0) -> None:
    """Take pictures for some time, and at least one."""
    end = time.monotonic() + seconds
    while True:
        picture = Image.open(BytesIO(page.screenshot())).convert("RGB")
        if not frames or picture.tobytes() != frames[-1][0].tobytes():
            frames.append((picture, time.monotonic()))
        if time.monotonic() >= end:
            return
        page.wait_for_timeout(PAUSE)


with sync_playwright() as playwright:
    browser = playwright.chromium.launch()
    page = browser.new_page(viewport={"width": 900, "height": 860})
    page.goto("http://localhost:8501")
    page.get_by_text("Models are loaded on the GPU").wait_for(timeout=300_000)
    look(page, 1.5)
    box = page.get_by_test_id("stChatInputTextArea")
    box.fill(QUESTION)
    look(page, 1)
    box.press("Enter")
    started = time.monotonic()
    while not page.get_by_text("Done in").count():
        look(page)
        page.wait_for_timeout(PAUSE)
        if time.monotonic() - started > 120:
            sys.exit("no answer after two minutes")
    look(page, 1)
    boxes = page.get_by_test_id("stExpander")
    page.get_by_text("Download as a spreadsheet").scroll_into_view_if_needed()
    look(page, 4)
    source = next(b for b in boxes.all() if "crease in" in b.locator("summary").inner_text())
    source.locator("summary").click()
    page.wait_for_timeout(800)
    source.get_by_role("img").last.scroll_into_view_if_needed()
    look(page, 4)
    text = page.locator("body").inner_text()
    browser.close()

now = time.monotonic()
times = [taken for _, taken in frames] + [now]
frames[0][0].save(
    RECORDING,
    save_all=True,
    append_images=[picture for picture, _ in frames[1:]],
    duration=[round(1000 * (after - before)) for before, after in pairwise(times)],
    loop=0,
    optimize=True,
)
print(text)
print(
    f"\n{len(frames)} pictures, {times[-1] - times[0]:.0f} s, {RECORDING.stat().st_size // 1000} kB"
)
missing = [part for part in EXPECTED if part not in text]
print(f"not on the page: {missing}" if missing else "everything expected is on the page")
sys.exit(bool(missing))
