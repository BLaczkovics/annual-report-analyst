"""Asks a question on the page, inside the container of the app, and prints what stands there."""

import sys

from streamlit.testing.v1 import AppTest

page = AppTest.from_file("/app/src/analyst/ui/app.py").run(timeout=300)
print([box.value for box in (*page.success, *page.info, *page.warning, *page.error)])
page.chat_input[0].set_value("What were MOL's total assets in 2025?").run(timeout=300)
for step in page.status[-1].markdown:
    print(step.value)
print(page.expander[-1].label if page.expander else "no answer")
print("The page answered:", page.status[-1].label)
sys.exit(not page.status[-1].label.startswith(("Done in", "Recorded answer")))
