"""Asks the real model questions whose date or period the statements do not have, or do.

    PYTHONPATH=src python docs/evidence/T34/ask.py

With the code of v1.0, the first six got the figure of a full year or of another year, unsaid.
"""

import sys

from analyst.config import Settings
from analyst.graph.build import Analyst
from analyst.llm import LLM
from analyst.store import Store

FULL_YEARS = "The statements have full years and their last day only."
QUESTIONS = (
    ("What were MVM's total assets at 31.12.2022?", "The reports I have do not cover 2022."),
    (
        "How did MOL's net debt change from 31.12.2022 to 31.12.2024?",
        "Not in the reports I have: 2022.",
    ),
    ("What was MOL's revenue in the first nine months of 2025?", FULL_YEARS),
    ("What was MVM's cash at 30 June 2025?", FULL_YEARS),
    ("MOL net profit in March 2025", FULL_YEARS),
    ("What was MVM's equity at the beginning of 2025?", FULL_YEARS),
    ("What were MOL's total assets as of 31.12.2024?", "HUF 8,474,001 million"),
    ("How much cash did MVM have in December 2025?", "HUF 271,030 million"),
    ("What was MOL's average net debt from 2023 to 2025?", "average net debt was HUF 726,608"),
    ("What was MVM's average EBITDA margin 2023-2025?", "I do not work out this average."),
    ("What was MOL's revenue in euros in 2025?", "I do not convert currencies."),
)

settings = Settings.from_env()
analyst = Analyst(LLM(settings), Store(settings.database))
wrong = 0
for question, expected in QUESTIONS:
    text = analyst.answer(question)["answer"].text
    is_right = expected in text
    wrong += not is_right
    first = text.split("\n\n")[0]
    print(f"{'as expected' if is_right else 'WRONG'}: {question}\n    {first}\n")
print(f"{len(QUESTIONS) - wrong} of {len(QUESTIONS)} as expected")
sys.exit(bool(wrong))
