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
from analyst.llm import LLM
from analyst.rag.graph import KEPT, Searcher
from analyst.rag.rerank import Reranker
from analyst.store import Store
from analyst.types import SearchResult

SEARCHES = Path(__file__).with_name("passages.yaml")
SETS = (
    ("Searches the prompts were chosen with", "chosen_on"),
    ("Unseen searches", "unseen"),
    ("In everyday words", "everyday"),
    ("In everyday words, unseen", "everyday_unseen"),
)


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


def searches(name: str = "chosen_on") -> list[Search]:
    """The searches the prompts were chosen with, the "unseen" ones, or those in everyday words."""
    text = SEARCHES.read_text(encoding="utf-8")
    return [Search.model_validate(search) for search in yaml.safe_load(text)[name]]


@dataclass
class Score:
    """Adds up what a model made of the searches."""

    answerable: int = 0
    answered: int = 0  # at least one passage kept that answers
    empty: int = 0  # searches without an answer in the reports
    said_so: int = 0
    kept: int = 0
    right: int = 0  # kept, and answers
    shown: int = 0  # passages of the first pass that answer, the same for every model
    shown_kept: int = 0
    second: int = 0
    failed: int = 0

    def add(self, found: SearchResult, search: Search) -> None:
        fitting = set(search.fitting)
        kept = {passage.id for passage in found.found}
        first = {passage.id for passage in found.passages[:KEPT]} & fitting
        self.answerable += bool(fitting)
        self.answered += bool(kept & fitting)
        self.empty += not fitting
        self.said_so += not fitting and not kept and not found.failed
        self.kept += len(kept)
        self.right += len(kept & fitting)
        self.shown += len(first)
        self.shown_kept += len(first & kept)
        self.second += len(found.queries) > 1
        self.failed += bool(found.failed)


def share(part: int, whole: int) -> str:
    return f"{part} of {whole} ({part / whole:.0%})" if whole else "none"


def compare_rerankers(settings: Settings, folders: Sequence[str]) -> Iterator[str]:
    """The first pass up to the passages that the language model would judge."""
    llm, store = LLM(settings), Store(settings.database)
    ways: list[tuple[str, Reranker]] = [("none, order of the search", NoOrder(settings))]
    for folder in folders:
        reranker = Reranker(settings.model_copy(update={"reranker": Path(folder)}))
        reranker.load()
        ways.append((Path(folder).name, reranker))

    for title, name in SETS:
        cases = [case for case in searches(name) if case.fitting]
        if not cases:
            continue
        yield (
            f"**{title}**, those with an answer in the reports ({len(cases)})\n\n"
            f"| Reranker | A passage that answers is kept | Passages kept that answer"
            " | The first one answers | One of the first three answers"
            " | Time for reranking, median | Longest |\n|---|---|---|---|---|--:|--:|"
        )
        start = Searcher(llm, ways[0][1], store)
        states = []
        for case in cases:
            state = start.start(case.question, case.look_for, case.company, case.years)
            state |= start.rewrite(state)
            states.append(state | start.retrieve(state))
        for way, reranker in ways:
            searcher, seconds, good = Searcher(llm, reranker, store), [], []
            for case, state in zip(cases, states, strict=True):
                started = time.perf_counter()
                chosen = searcher.rerank(state)["chosen"]
                seconds.append(time.perf_counter() - started)
                good.append([passage.id in case.fitting for passage in chosen])
            yield (
                f"| {way} | {share(sum(map(any, good)), len(good))}"
                f" | {share(sum(map(sum, good)), sum(map(len, good)))}"
                f" | {share(sum(g[0] for g in good), len(good))}"
                f" | {share(sum(any(g[:3]) for g in good), len(good))}"
                f" | {median(seconds):.2f} s | {max(seconds):.2f} s |"
            )
        yield ""


def compare_models(settings: Settings, names: Sequence[str]) -> Iterator[str]:
    """The whole module with each model, on both sets of searches."""
    store = Store(settings.database)
    for title, name in SETS:
        cases = searches(name)
        if not cases:
            continue
        yield (
            f"**{title}** ({len(cases)})\n\n"
            "| Model | Passage that answers is kept | No answer there: said so"
            " | Kept passages that answer | Answering passages of the first pass that were kept"
            " | Second passes | Not judged | Time in the model, median |\n"
            "|---|---|---|---|---|--:|--:|--:|"
        )
        for model in names:
            llm = LLM(settings.model_copy(update={"model": model}))
            if settings.mode != "replay":
                llm.load()
            searcher, score, seconds = Searcher(llm, Reranker(settings), store), Score(), []
            for case in cases:
                found, calls = searcher.search(
                    case.question, case.look_for, case.company, case.years
                )
                score.add(found, case)
                seconds.append(sum(call.model_seconds for call in calls))
            yield (
                f"| {model} | {share(score.answered, score.answerable)}"
                f" | {share(score.said_so, score.empty)} | {share(score.right, score.kept)}"
                f" | {share(score.shown_kept, score.shown)} | {score.second} | {score.failed}"
                f" | {median(seconds):.1f} s |"
            )
        yield ""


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
