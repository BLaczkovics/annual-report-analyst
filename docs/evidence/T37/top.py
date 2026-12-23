"""Look in a browser where the page stands: when it opens, after answers, and after scrolling.

uvx playwright install --with-deps chromium-headless-shell
uv run --no-project --with playwright python docs/evidence/T37/top.py [ADDRESS]

The address is http://localhost:8501 if none is given. The questions are recorded ones, so the app
can also run in replay mode. Ends with 1 if the title or a question is not visible at 1366 x 768.
"""

import sys

from playwright.sync_api import Page, sync_playwright

ADDRESS = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8501"
QUESTIONS = (
    "What were MOL's total assets in 2025?",
    "Net debt / EBITDA for MOL and MVM, both years, same definition for both please",
    "When does MVM's debt fall due? Maturity table as at end 2025",
)
WINDOWS = ((1366, 768), (390, 800))
SETTLED = 1500  # milliseconds after an answer, longer than Streamlit goes on scrolling
LONGEST = 300_000  # milliseconds for an answer, enough without a GPU
POSITION = """number => {
  const parts = document.querySelectorAll('[data-testid=stChatMessage]');
  const part = number ? parts[2 * number - 2] : document.querySelector('h1');
  const input = document.querySelector('[data-testid=stChatInput]').getBoundingClientRect();
  const header = document.querySelector('[data-testid=stHeader]').getBoundingClientRect();
  const {top, bottom} = part.getBoundingClientRect();
  return [Math.round(top), top >= header.bottom - 1 && bottom <= input.top];
}"""


def look(page: Page, number: int, what: str) -> bool:
    """Print how far below the upper edge the title or the question is, and if it can be read."""
    top, visible = page.evaluate(POSITION, number)
    width = page.evaluate("innerWidth")
    print(f"{width:>6} | {what:<25} | {top:>6} | {'visible' if visible else 'NOT VISIBLE'}")
    return bool(visible)


def visit(page: Page) -> list[bool]:
    page.goto(ADDRESS)
    page.get_by_text("I cannot answer questions about other").wait_for(timeout=LONGEST)
    typed = page.get_by_test_id("stChatInputTextArea")
    page.wait_for_timeout(SETTLED)
    seen = [look(page, 0, "title, page opened")]
    for number, question in enumerate(QUESTIONS, 1):
        typed.fill(question)
        typed.press("Enter")
        # The list of steps is named so when the answer is there.
        ended = (
            page.get_by_test_id("stExpander")
            .get_by_text("replayed in")
            .or_(page.get_by_test_id("stExpander").get_by_text("Done in"))
        )
        ended.nth(number - 1).wait_for(timeout=LONGEST)
        page.wait_for_timeout(SETTLED)
        seen.append(look(page, number, f"question {number}, answered"))
    return seen


with sync_playwright() as playwright:
    browser = playwright.chromium.launch()
    print(f"{'window':>6} | {'what':<25} | {'top':>6} |")
    results = {}
    for width, height in WINDOWS:
        page = browser.new_page(viewport={"width": width, "height": height})
        results[width] = visit(page)
        page.close()
    browser.close()

for width, seen in results.items():
    print(f"{width} pixels wide: {sum(seen)} of {len(seen)} visible")
sys.exit(not all(results[1366]))
