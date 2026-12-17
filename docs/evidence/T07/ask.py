"""Runs inside the app container: what the page says, and one real answer."""

import logging
import time

from streamlit.testing.v1 import AppTest

from analyst.config import Settings
from analyst.llm import LLM

logging.disable(logging.WARNING)  # Streamlit warns that this is not a browser session
started = time.perf_counter()
page = AppTest.from_file("src/analyst/ui/app.py").run(timeout=600)
print(f"page after {time.perf_counter() - started:.1f} s, models loaded:")
for element in [*page.info, *page.success, *page.warning, *page.error, *page.exception]:
    print(f"  [{element.type}] {element.value}")

settings = Settings.from_env()
if settings.mode == "live":
    llm = LLM(settings)
    for state in llm.states():
        print(f"  {state}")
    call = llm.complete("What is an operating margin? Answer in one sentence.").calls[0]
    print(f"  answer after {call.seconds:.1f} s, {call.output_tokens} tokens: {call.text}")
