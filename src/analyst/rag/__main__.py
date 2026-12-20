"""Use the search module alone, and show what each pass did.

python -m analyst.rag "Does MOL hold any cryptocurrencies?" MOL 2025
"""

import sys
from collections.abc import Iterator

from analyst.config import Settings
from analyst.llm import LLM
from analyst.rag.graph import KEPT, Searcher
from analyst.rag.rerank import Reranker
from analyst.store import Store
from analyst.types import SearchResult


def show(result: SearchResult) -> Iterator[str]:
    if not result.queries:
        yield "Result: the question has no word to search for."
        return
    for number, queries in enumerate(result.queries):
        yield f"Pass {number + 1}, searched for:"
        yield from (f"  {query}" for query in queries)
        yield "\n| Place | Report | PDF page | Section | Search | Reranker | Verdict |"
        yield "|--:|---|--:|---|--:|--:|---|"
        for place, p in enumerate(result.passages[KEPT * number : KEPT * (number + 1)], start=1):
            section = p.section.replace("|", "\\|")[-60:]
            yield (
                f"| {place} | {p.report} | {p.page_pdf} | {section} | {p.score:.2f}"
                f" | {p.rerank_score or 0:.2f} | {p.grade or 'not judged'} |"
            )
        yield ""
    found = len(result.found)
    if found:
        yield f"Result: {found} passage{'s that answer' if found > 1 else ' that answers'}."
    else:
        yield f"Result: stopped. {result.failed}" if result.failed else "Result: no evidence."


def main() -> int:
    if len(sys.argv) < 4:
        print(__doc__)
        return 2
    question, company, *years = sys.argv[1:]
    settings = Settings.from_env()
    llm, store = LLM(settings), Store(settings.database)
    reports = [f"{name} {year}" for name, known in store.reports.items() for year in known]
    if unknown := [year for year in years if f"{company} {year}" not in reports]:
        print(f"No report for {company} {', '.join(unknown)}. There are: {', '.join(reports)}.")
        return 2
    searcher = Searcher(llm, Reranker(settings), store)
    result, _ = searcher.search(question, "", company, [int(year) for year in years])
    print("\n".join(show(result)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
