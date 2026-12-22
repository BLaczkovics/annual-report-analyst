"""Put the 20 questions to the agent and to the baseline, three times each (EV-6, EV-8).

    python -m evaluation.answers                   writes results/answers.jsonl
    python -m evaluation.answers two-slots         writes results/two-slots/answers.jsonl

One line for each answer, with its times and what led to it. The points belong to the first file.
Takes about 25 minutes on an RTX 3060. Stop the app first: an open page loads its own model every
five seconds. If a model had to be loaded during a run, the run is marked and does not count.
"""

import json
import sys
import time
from collections.abc import Iterator, Sequence
from pathlib import Path
from typing import Any

from analyst.config import Settings
from analyst.graph.build import Analyst
from analyst.llm import LLM, LLMError
from analyst.store import Store
from analyst.ui.describe import describe
from evaluation.baseline import Baseline
from evaluation.questions import Question, load

RESULTS = Path(__file__).with_name("results")
RUNS = 3
LOADING = 1.0  # seconds; a model that is in memory already reports a few milliseconds
FILE = "answers.jsonl"


class Watched(LLM):
    """The client of the app, which also keeps what Ollama says about its time."""

    def __init__(self, settings: Settings) -> None:
        super().__init__(settings)
        self.reset()

    def reset(self) -> None:
        self.calls = 0
        self.model_seconds = 0.0
        self.loading_seconds = 0.0
        self.prompt_tokens = 0
        self.output_tokens = 0

    def _send(self, method: str, path: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
        response = super()._send(method, path, body)
        if path in ("/api/chat", "/api/embed"):
            self.model_seconds += response.get("total_duration", 0) / 1e9
            self.loading_seconds = max(self.loading_seconds, response.get("load_duration", 0) / 1e9)
        if path == "/api/chat":
            self.calls += 1
            self.prompt_tokens += response.get("prompt_eval_count", 0)
            self.output_tokens += response.get("eval_count", 0)
        return response


def ask_agent(analyst: Analyst, question: str) -> tuple[str, list[str]]:
    steps, text = [], ""
    for node, state in analyst.stream(question):
        steps.append(f"{node}: {describe(node, state)}")
        if "answer" in state:
            text = state["answer"].text
    return text, steps


def ask_baseline(baseline: Baseline, question: str) -> tuple[str, list[str]]:
    text, passages, _ = baseline.answer(question)
    return text, [f"passage: PDF page {p.page_pdf}, {p.section}" for p in passages]


def run(
    llm: Watched, store: Store, questions: Sequence[Question], runs: int
) -> Iterator[dict[str, Any]]:
    """One system after the other in each run, so that both meet the same state of the server."""
    analyst, baseline = Analyst(llm, store), Baseline(llm, store)
    for number in range(1, runs + 1):
        for system in ("agent", "baseline"):
            for question in questions:
                llm.reset()
                started, error = time.perf_counter(), ""
                text = ""
                steps: list[str] = []
                try:
                    if system == "agent":
                        text, steps = ask_agent(analyst, question.question)
                    else:
                        text, steps = ask_baseline(baseline, question.question)
                except LLMError as problem:
                    error = str(problem)
                yield {
                    "system": system,
                    "run": number,
                    "question": question.number,
                    "answer": text,
                    "error": error,
                    "seconds": round(time.perf_counter() - started, 2),
                    "model_seconds": round(llm.model_seconds, 2),
                    "calls": llm.calls,
                    "prompt_tokens": llm.prompt_tokens,
                    "output_tokens": llm.output_tokens,
                    "loaded_again": llm.loading_seconds > LOADING,
                    "steps": steps,
                }


def main() -> int:
    results = RESULTS.joinpath(*sys.argv[1:])
    results.mkdir(parents=True, exist_ok=True)
    settings = Settings.from_env()
    llm = Watched(settings)
    if settings.mode != "replay":
        llm.load()
    loaded = 0
    with (results / FILE).open("w", encoding="utf-8") as file:
        for entry in run(llm, Store(settings.database), load(), RUNS):
            file.write(json.dumps(entry, ensure_ascii=False) + "\n")
            file.flush()
            loaded += entry["loaded_again"]
            words = f"{entry['system']}, run {entry['run']}, question {entry['question']}"
            print(f"{words}: {entry['seconds']} s {entry['error']}", flush=True)
    print(f"answers during which a model was loaded again: {loaded}")
    return int(bool(loaded))


if __name__ == "__main__":
    sys.exit(main())
