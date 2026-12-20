"""Compare rerankers, and language models for rewriting and grading, on labelled passages.

    python -m evaluation.passages rerankers models/ms-marco-minilm-l6 models/bge-reranker-v2-m3
    python -m evaluation.passages models qwen3:8b qwen3:1.7b

The searches are in passages.yaml. All rerankers get the same queries and the same passages.
"""

import sys
import time
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from pathlib import Path
from statistics import median

import yaml
from pydantic import BaseModel

from analyst.config import Settings
from analyst.llm import LLM, InvalidAnswer
from analyst.rag.graph import Searcher
from analyst.rag.rerank import Reranker
from analyst.store import Store
from analyst.types import Passage, SearchResult

SEARCHES = Path(__file__).with_name("passages.yaml")


class Search(BaseModel):
    number: int
    question: str
    company: str
    years: list[int]
    look_for: str
    fitting: list[str]
    partly: list[str]


class NoOrder(Reranker):
    """Leaves the passages as the search has put them."""

    def scores(self, query: str, texts: Sequence[str]) -> list[float]:
        return [1 / place for place in range(1, len(texts) + 1)]


@dataclass(frozen=True)
class Grades:
    """What a model said about passages whose labels are known."""

    right: int  # chosen and fitting
    chosen: int
    fitting: int  # among the passages shown


def searches() -> list[Search]:
    text = SEARCHES.read_text(encoding="utf-8")
    return [Search.model_validate(search) for search in yaml.safe_load(text)["searches"]]


def grades(found: SearchResult, search: Search) -> Grades:
    chosen = {passage.id for passage in found.found}
    shown = {passage.id for passage in found.passages}
    fitting = set(search.fitting)
    return Grades(len(chosen & fitting), len(chosen), len(shown & fitting))


def share(part: int, whole: int) -> str:
    return f"{part} of {whole} ({part / whole:.0%})" if whole else "none"


def compare_rerankers(settings: Settings, folders: Sequence[str]) -> Iterator[str]:
    """The first pass up to the passages that the language model would judge."""
    llm, store, cases = LLM(settings), Store(settings.database), searches()
    ways: list[tuple[str, Reranker]] = [("none, order of the search", NoOrder(settings))]
    for folder in folders:
        reranker = Reranker(settings.model_copy(update={"reranker": Path(folder)}))
        reranker.load()
        ways.append((Path(folder).name, reranker))

    start = Searcher(llm, ways[0][1], store)
    states = []
    for case in cases:
        state = start.start(case.question, case.look_for, case.company, case.years)
        state |= start.rewrite(state)
        states.append(state | start.retrieve(state))

    yield (
        "| Reranker | Searches with a fitting passage | Fitting among those kept | First is fitting"
        " | Time per search, median | Longest |\n|---|---|---|---|--:|--:|"
    )
    for name, reranker in ways:
        searcher, seconds = Searcher(llm, reranker, store), []
        hits = kept = right = first = 0
        answered = [case for case in cases if case.fitting]
        for case, state in zip(cases, states, strict=True):
            started = time.perf_counter()
            chosen: list[Passage] = searcher.rerank(state)["chosen"]
            seconds.append(time.perf_counter() - started)
            if case.fitting:
                good = [passage.id in case.fitting for passage in chosen]
                hits, kept, right = hits + any(good), kept + len(good), right + sum(good)
                first += good[0]
        yield (
            f"| {name} | {share(hits, len(answered))} | {share(right, kept)}"
            f" | {share(first, len(answered))} | {median(seconds):.2f} s | {max(seconds):.2f} s |"
        )


def compare_models(settings: Settings, names: Sequence[str]) -> Iterator[str]:
    """The whole module with each model. The first one named is the main model."""
    store, cases = Store(settings.database), searches()
    answered = [case for case in cases if case.fitting]
    yield f"Fitting passages are there for {len(answered)} of {len(cases)} searches.\n"
    yield (
        "| Model | Answered: kept a fitting passage | Nothing to find: said so"
        " | Kept and fitting | Fitting ones kept | Second passes | Invalid | Time per search |"
    )
    yield "|---|---|---|---|---|--:|--:|--:|"
    for name in names:
        llm = LLM(settings.model_copy(update={"model": name}))
        if settings.mode != "replay":
            llm.load()
        searcher = Searcher(llm, Reranker(settings), store)
        hits = said = right = chosen = fitting = second = invalid = 0
        seconds = []
        for case in cases:
            started = time.perf_counter()
            try:
                found, _ = searcher.search(case.question, case.look_for, case.company, case.years)
            except InvalidAnswer:
                invalid += 1
                continue
            seconds.append(time.perf_counter() - started)
            result = grades(found, case)
            hits += result.right > 0
            said += not case.fitting and not found.found
            right, chosen = right + result.right, chosen + result.chosen
            fitting += result.fitting
            second += len(found.queries) > 1
        yield (
            f"| {name} | {share(hits, len(answered))} | {share(said, len(cases) - len(answered))}"
            f" | {share(right, chosen)} | {share(right, fitting)} | {second} | {invalid}"
            f" | {median(seconds):.1f} s |"
        )


def main() -> int:
    ways = {"rerankers": compare_rerankers, "models": compare_models}
    if len(sys.argv) < 3 or sys.argv[1] not in ways:
        print(__doc__)
        return 2
    for line in ways[sys.argv[1]](Settings.from_env(), sys.argv[2:]):
        print(line, flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
