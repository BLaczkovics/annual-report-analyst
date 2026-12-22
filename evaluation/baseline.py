"""Plain RAG, to compare the agent with: one search, one call of the same model (EV-6).

    python -m evaluation.baseline "What were MOL's total assets in 2025?"
    python -m evaluation.baseline --pages      read the statements into statement_pages.json again

It has the same passages, embeddings and language model as the agent, and the same search by
meaning and by words, over all reports at once. It has no reranker and no second search. The agent
has the balance sheet, income statement and cash flow as checked figures. Here they are passages
like all others, cut by the same rules. Without them, the baseline could not answer questions about
figures, and the comparison would say nothing.
"""

import json
import math
import re
import sys
from collections.abc import Sequence
from pathlib import Path

from analyst.config import Settings
from analyst.llm import LLM, Call
from analyst.rag.search import by_words, combine
from analyst.store import Store
from analyst.types import Passage

STATEMENTS = Path(__file__).with_name("statement_pages.json")
# Passages in the prompt. The agent judged 8 for each pass too, and judges 12 since T26. A new run
# of this baseline would need new points by hand.
KEPT = 8
REPORTS = [("MOL", 2024), ("MOL", 2025), ("MVM", 2024), ("MVM", 2025)]

PROMPT = """\
You answer questions about the annual reports of MOL and MVM for 2024 and 2025. Use only these \
passages from the reports:

{passages}

Answer the question completely and briefly. Give every figure with its currency and unit. Behind \
every figure and every statement, name the report and the page it is from, in this form: (MOL \
annual report 2025, PDF page 12). If the passages do not hold the answer, or only a part of it, \
say what is missing. Do not guess.

Question: {question}"""


class Baseline:
    def __init__(self, llm: LLM, store: Store) -> None:
        self._llm = llm
        self._store = store
        self._statements = [
            Passage.model_validate(entry) for entry in json.loads(STATEMENTS.read_text("utf-8"))
        ]
        self._vectors = llm.embed([f"{p.section}\n{p.text}" for p in self._statements])

    def search(self, question: str) -> list[Passage]:
        (vector,) = self._llm.embed([question])
        passages = [
            passage.model_copy(update={"score": similarity(vector, own)})
            for passage, own in zip(self._statements, self._vectors, strict=True)
        ]
        for company, year in REPORTS:
            passages += self._store.search(company, [year], vector)
        by_meaning = [titled(p) for p in sorted(passages, key=lambda p: (-p.score, p.id))]
        return combine(by_meaning, by_words(question, by_meaning), limit=KEPT)

    def answer(self, question: str) -> tuple[str, list[Passage], tuple[Call, ...]]:
        found = self.search(question)
        texts = "\n\n".join(f"[PDF page {p.page_pdf}] {p.section}\n{p.text}" for p in found)
        reply = self._llm.complete(PROMPT.format(passages=texts, question=question))
        return reply.value, found, reply.calls


def titled(passage: Passage) -> Passage:
    """With the report in the heading, so that the words of a question find company and year."""
    if passage.section.startswith(passage.report):
        return passage
    return passage.model_copy(update={"section": f"{passage.report} > {passage.section}"})


def similarity(one: Sequence[float], other: Sequence[float]) -> float:
    return math.sumprod(one, other) / (math.hypot(*one) * math.hypot(*other))


def read_statements(raw: Path) -> list[Passage]:
    """Cut the pages of the statements by the rules for commentary and notes."""
    from ingest import chunk, manifest  # the rest works without the reports

    found = []
    for report in manifest.load().reports:
        title = f"{report.company} annual report {report.fiscal_year}"
        names = {
            page: name
            for name, place in report.statements.items()
            for page in range(place.pages[0], place.pages[1] + 1)
        }
        # All statements at once: a header is only known by its repetition on other pages.
        (offset,) = {place.printed_offset for place in report.statements.values()}
        pages = chunk.read_words(raw / report.pdf.file, sorted(names))
        for part in chunk.passages(report.id, "notes", pages, offset):
            if not re.search(r"\d,\d", part.text):
                continue  # a heading at the end of a page
            name = names[part.page_pdf]
            found.append(
                Passage(
                    id=f"{report.id}/{name}/{part.page_pdf}/{part.number}",
                    company=report.company,
                    report=title,
                    year=report.fiscal_year,
                    kind="notes",
                    section=f"{title} > consolidated {name.replace('_', ' ')}",
                    text=part.text,
                    page_pdf=part.page_pdf,
                    page_printed=part.page_printed,
                    score=0,
                )
            )
    return found


def main() -> int:
    if sys.argv[1:] == ["--pages"]:
        found = [p.model_dump(exclude_defaults=True) for p in read_statements(Path("data/raw"))]
        STATEMENTS.write_text(json.dumps(found, indent=1, ensure_ascii=False) + "\n", "utf-8")
        print(f"{len(found)} passages in {STATEMENTS.name}")
        return 0
    settings = Settings.from_env()
    baseline = Baseline(LLM(settings), Store(settings.database))
    for question in sys.argv[1:]:
        text, found_, _ = baseline.answer(question)
        print(f"Question: {question}\n")
        for passage in found_:
            print(f"  PDF page {passage.page_pdf}, {passage.section[:100]}")
        print(f"\n{text}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
