"""How long do answers take when several people ask at once, and where does the time go (LT-1 to 4)?

    python -m evaluation.load run load 1 200       200 queries, one at a time
    python -m evaluation.load run load 2 50        the first 50 of them, two at a time
    python -m evaluation.load report load          the tables
    python -m evaluation.load compare load load-two-slots       before and after a change

The results are in results/load, or in another folder that is named instead. Each worker asks its
next question when it has an answer. Stop the app first. The user guide says how to measure the
graphics card at the same time.
"""

import json
import math
import random
import sys
import threading
import time
from collections import defaultdict
from collections.abc import Callable, Iterable, Iterator, Sequence
from datetime import UTC, datetime
from itertools import product
from pathlib import Path
from queue import Empty, SimpleQueue
from typing import Any, Protocol

from pydantic import BaseModel

from analyst.config import Settings
from analyst.graph.build import Analyst, Event
from analyst.llm import LLM, Call, InvalidAnswer, LLMError, Reply
from analyst.rag.graph import Searcher
from analyst.rag.rerank import Reranker
from analyst.store import Store

RESULTS = Path(__file__).with_name("results")
GRAPHICS_CARD = "gpu.csv"  # written by nvidia-smi during the test
SEED = 28  # for the choice and the order of the queries

KINDS = {
    "figure": 40,
    "ratio": 30,
    "change": 30,
    "calculation": 20,
    "change and reason": 20,
    "explanation": 50,
    "outside": 10,
}
COMPANIES = ("MOL", "MVM")
YEARS = (2024, 2025)
LINES = (
    "total assets",
    "equity",
    "inventories",
    "revenue",
    "operating profit",
    "profit before tax",
    "net profit",
    "income tax",
    "depreciation",
    "operating cash flow",
    "current liabilities",
    "current assets",
)
RATIOS = (
    "current ratio",
    "quick ratio",
    "net margin",
    "operating margin",
    "EBITDA margin",
    "equity ratio",
    "free cash flow",
    "return on equity",
)
SHARES = ("inventories", "equity", "current assets", "current liabilities", "cash")
REASONS = ("revenue", "operating profit", "net profit", "operating cash flow", "depreciation")
TOPICS = (
    "credit risk",
    "liquidity risk",
    "provisions",
    "leases",
    "impairment of assets",
    "emission allowances",
    "related parties",
    "hedge accounting",
    "events after the end of the year",
    "climate change",
    "goodwill",
    "deferred tax",
    "government grants",
)
OUTSIDE = (
    "What will {company}'s share price be next month?",
    "Who is the best tennis player in the world?",
    "What was Shell's revenue in {year}?",
    "Should I buy bonds of {company}?",
    "How is the weather in Budapest today?",
    "Write a poem about {company}.",
    "What was OMV's net profit in {year}?",
)

# The step that asks for each kind of answer. A step can ask for two kinds.
NODES = {
    "Draft": "plan",
    "Formula": "plan",
    "Queries": "rewrite",
    "Verdicts": "grade",
    "Choice": "synthesise",
    "Reading": "synthesise",
}
WRITES = {
    "Draft": "the plan",
    "Formula": "the lines of a calculation",
    "Queries": "the queries of a search",
    "Verdicts": "a verdict on each passage",
    "Choice": "which figures and statements answer",
    "Reading": "quotes and sentences from the passages",
}


class Query(BaseModel):
    number: int
    kind: str
    question: str


class ModelCall(BaseModel):
    node: str
    writes: str = ""
    seconds: float
    waiting: float
    first_token: float
    loading: float
    reading: float
    writing: float
    prompt_tokens: int
    output_tokens: int
    valid: bool

    @property
    def work(self) -> float:
        return self.loading + self.reading + self.writing


class NodeTime(BaseModel):
    node: str
    seconds: float


class Row(BaseModel):
    """One query: how long it took, and where the time went."""

    level: int
    number: int
    kind: str
    question: str
    seconds: float
    nodes: list[NodeTime]
    calls: list[ModelCall]
    answer: str
    error: str = ""

    @property
    def waiting(self) -> float:
        return sum(call.waiting for call in self.calls)

    @property
    def service(self) -> float:
        return self.seconds - self.waiting


class Summary(BaseModel):
    level: int  # queries at the same time
    queries: int
    errors: int
    seconds: float
    started: float = 0  # seconds since 1970
    gpu_busy: float | None = None  # percent
    gpu_memory: float | None = None  # MiB, the most


class Watchable(Protocol):
    def watch(self, question: str) -> Iterator[Event]: ...


class Watched(LLM):
    """The client of the app, which also keeps every call and what went wrong."""

    def __init__(self, settings: Settings) -> None:
        super().__init__(settings)
        self.reset()

    def reset(self) -> None:
        self.calls: list[ModelCall] = []
        self.failures: list[str] = []  # also those the app deals with

    def complete(self, prompt: str, schema: type[BaseModel] | None = None) -> Reply[Any]:
        name = schema.__name__ if schema else ""
        try:
            reply = super().complete(prompt, schema) if schema else super().complete(prompt)
        except LLMError as error:
            if isinstance(error, InvalidAnswer):
                self._keep(name, error.calls, valid=False)
            self.failures.append(f"{type(error).__name__}: {error}")
            raise
        self._keep(name, reply.calls, valid=True)
        return reply

    def _keep(self, name: str, calls: Sequence[Call], *, valid: bool) -> None:
        for number, call in enumerate(calls, 1):
            self.calls.append(
                ModelCall(
                    node=NODES.get(name, "other"),
                    writes=WRITES.get(name, ""),
                    seconds=round(call.seconds, 3),
                    waiting=round(call.waiting_seconds, 3),
                    first_token=round(call.first_token_seconds, 3),
                    loading=round(call.loading_seconds, 3),
                    reading=round(call.reading_seconds, 3),
                    writing=round(
                        call.model_seconds - call.loading_seconds - call.reading_seconds, 3
                    ),
                    prompt_tokens=call.prompt_tokens,
                    output_tokens=call.output_tokens,
                    valid=valid and number == len(calls),
                )
            )


def queries() -> list[Query]:
    """200 different questions, the same each time. The kinds are mixed evenly."""
    chance = random.Random(SEED)
    both = [*product(COMPANIES, YEARS)]
    change = "How did {company}'s {line} change in {year}"
    made = {
        "figure": _filled("What was {company}'s {line} in {year}?", both, LINES),
        "ratio": _filled("What was {company}'s {line} in {year}?", both, RATIOS),
        "change": _filled(change + " against the year before?", both, LINES),
        "calculation": _filled(
            "What share of {company}'s total assets was {line} at the end of {year}?", both, SHARES
        ),
        "change and reason": _filled(change + ", and what was the reason?", both, REASONS),
        "explanation": _filled(
            "What does {company} say about {line} in its {year} report?", both, TOPICS
        ),
        "outside": list(dict.fromkeys(_filled("{line}", both, OUTSIDE))),
    }
    mixed = [
        ((place + 0.5) / count, kind, text)
        for kind, count in KINDS.items()
        for place, text in enumerate(chance.sample(made[kind], count))
    ]
    return [
        Query(number=number, kind=kind, question=text)
        for number, (_, kind, text) in enumerate(sorted(mixed), 1)
    ]


def _filled(form: str, both: Iterable[tuple[str, int]], lines: Sequence[str]) -> list[str]:
    return [
        form.replace("{line}", line).format(company=company, year=year)
        for line in lines
        for company, year in both
    ]


def warm_up() -> list[str]:
    """Asked before a test, and not counted. They use every model and every step."""
    return [
        "What was MVM's revenue in 2023?",
        "What was MOL's net debt in 2023?",
        "What does MVM say about its employees in its 2023 report?",
    ]


def run_level(
    systems: Sequence[tuple[Watchable, Watched]],
    asked: Sequence[Query],
    keep: Callable[[Row], None],
) -> Summary:
    """Every system is a worker of its own. All of them take their queries from one list."""
    waiting: SimpleQueue[Query] = SimpleQueue()
    for query in asked:
        waiting.put(query)
    rows: list[Row] = []
    one_at_a_time = threading.Lock()

    def work(system: Watchable, llm: Watched) -> None:
        while True:
            try:
                query = waiting.get_nowait()
            except Empty:
                return
            row = measure(system, llm, query, len(systems))
            with one_at_a_time:
                rows.append(row)
                keep(row)

    started, clock = time.time(), time.perf_counter()
    workers = [threading.Thread(target=work, args=system) for system in systems]
    for worker in workers:
        worker.start()
    for worker in workers:
        worker.join()
    return Summary(
        level=len(systems),
        queries=len(rows),
        errors=sum(bool(row.error) for row in rows),
        seconds=round(time.perf_counter() - clock, 2),
        started=started,
    )


def measure(system: Watchable, llm: Watched, query: Query, level: int) -> Row:
    llm.reset()
    nodes: list[NodeTime] = []
    answer, error = "", ""
    started = time.perf_counter()
    try:
        for event in system.watch(query.question):
            if event.seconds is None:
                continue
            nodes.append(NodeTime(node=event.node, seconds=round(event.seconds, 3)))
            if event.state and "answer" in event.state:
                answer = event.state["answer"].text
    except Exception as problem:  # whatever it is, it belongs in the results
        error = f"{type(problem).__name__}: {problem}"
    seconds = time.perf_counter() - started
    return Row(
        level=level,
        number=query.number,
        kind=query.kind,
        question=query.question,
        seconds=round(seconds, 3),
        nodes=nodes,
        calls=llm.calls,
        answer=answer,
        error=error or "; ".join(llm.failures),
    )


def percentile(values: Iterable[float], percent: float) -> float:
    """The smallest measured value that so many percent of the values do not exceed."""
    ordered = sorted(values)
    return ordered[max(0, math.ceil(percent / 100 * len(ordered)) - 1)]


def graphics_card(
    lines: Iterable[str], start: float, end: float
) -> tuple[float | None, float | None]:
    """Mean use in percent and the most memory in MiB between two times."""
    busy, memory = [], []
    for line in lines:
        cells = [cell.strip() for cell in line.split(",")]
        if len(cells) != 3:
            continue  # the last line can be cut off
        taken = datetime.strptime(cells[0], "%Y/%m/%d %H:%M:%S.%f").replace(tzinfo=UTC)
        if start <= taken.timestamp() <= end:
            busy.append(float(cells[1]))
            memory.append(float(cells[2]))
    return (sum(busy) / len(busy), max(memory)) if busy else (None, None)


def report(rows: Sequence[Row], summaries: Sequence[Summary]) -> Iterator[str]:
    levels = {one.level: [row for row in rows if row.level == one.level] for one in summaries}
    yield from _table(
        "At once | Queries | Errors | p50 s | p95 s | p99 s | Longest s | Queries a minute",
        (
            [
                one.level,
                one.queries,
                one.errors,
                *_spread(row.seconds for row in levels[one.level]),
                f"{one.queries / one.seconds * 60:.1f}",
            ]
            for one in summaries
        ),
    )
    common = set.intersection(*({row.number for row in some} for some in levels.values()))
    yield f"**Waiting and work, the same {len(common)} queries at every level**"
    yield ""
    same = {level: [row for row in some if row.number in common] for level, some in levels.items()}
    yield from _table(
        "At once | p50 s | Longest s | Waiting for the model, median s | Work, median s",
        (
            [
                level,
                _median(row.seconds for row in some),
                f"{max(row.seconds for row in some):.1f}",
                _median(row.waiting for row in some),
                _median(row.service for row in some),
            ]
            for level, some in same.items()
        ),
    )
    yield from _table(
        "At once | Graphics card in use | Its memory, at most",
        (
            [
                one.level,
                "not measured" if one.gpu_busy is None else f"{one.gpu_busy:.0f}%",
                "not measured" if one.gpu_memory is None else f"{one.gpu_memory:,.0f} MiB",
            ]
            for one in summaries
        ),
    )
    for level, some in levels.items():
        yield from _by_step(level, some)
    for level, some in levels.items():
        yield from _by_call(level, some)
    for level, some in levels.items():
        yield f"**By kind of question, {level} at once**"
        yield ""
        kinds = [(kind, [row.seconds for row in some if row.kind == kind]) for kind in KINDS]
        yield from _table(
            "Kind | Queries | p50 s | p95 s | p99 s | Longest s",
            ([kind, len(seconds), *_spread(seconds)] for kind, seconds in kinds if seconds),
        )
    alone = {row.number: row.answer for row in levels.get(1, [])}
    for level, some in levels.items():
        both = [row for row in some if level != 1 and row.number in alone]
        if both:
            equal = sum(row.answer == alone[row.number] for row in both)
            yield (
                f"At {level} at once, {equal} of {len(both)} answers are word for word those of"
                " one at a time."
            )
    yield ""
    for row in rows:
        if row.error:
            yield f"- {row.level} at once, query {row.number}, {row.question} {row.error}"


def compare(before: Sequence[Row], after: Sequence[Row]) -> Iterator[str]:
    """The same queries before and after a change, level by level."""
    levels = sorted({row.level for row in before} & {row.level for row in after})
    pairs = {}
    for level in levels:
        old, new = ({r.number: r for r in rows if r.level == level} for rows in (before, after))
        pairs[level] = [(old[number], new[number]) for number in sorted(old.keys() & new.keys())]
    yield from _table(
        "At once | Queries | p50 s | p95 s | Longest s | Waiting, median s | Answers a minute"
        " | Same answer",
        (
            [
                level,
                len(both),
                *(
                    f"{old} → {new}"
                    for old, new in zip(
                        *(_measures(level, side) for side in zip(*both, strict=True)), strict=True
                    )
                ),
                f"{sum(old.answer == new.answer for old, new in both)} of {len(both)}",
            ]
            for level, both in pairs.items()
        ),
    )
    yield from _table(
        "At once | Kind | Queries | p50 s",
        (
            [
                level,
                kind,
                len(some),
                " → ".join(_median(r.seconds for r in side) for side in zip(*some, strict=True)),
            ]
            for level, both in pairs.items()
            for kind in KINDS
            if (some := [pair for pair in both if pair[0].kind == kind])
        ),
    )


def _measures(level: int, rows: Sequence[Row]) -> list[str]:
    seconds = [row.seconds for row in rows]
    waiting = _median(row.waiting for row in rows)
    # All workers are busy until the end, so the test takes the sum of their times by their number.
    a_minute = 60 * len(rows) * level / sum(seconds)
    p50, p95, _, longest = _spread(seconds)
    return [p50, p95, longest, waiting, f"{a_minute:.1f}"]


def _by_step(level: int, rows: Sequence[Row]) -> Iterator[str]:
    """The search has steps of its own. They are listed instead of it."""
    times: dict[str, list[float]] = defaultdict(list)
    waited: dict[str, float] = defaultdict(float)
    for row in rows:
        whole: dict[str, float] = defaultdict(float)
        for one in row.nodes:
            whole[one.node] += one.seconds
        for node, seconds in whole.items():
            times[node].append(seconds)
        for call in row.calls:
            waited[call.node] += call.waiting
    times.pop("research", None)
    everything = sum(row.seconds for row in rows)
    yield f"**By step, {level} at once** (all runs of a step in one query together)"
    yield ""
    yield from _table(
        "Step | Queries | p50 s | p95 s | p99 s | Longest s | Share of all time | Of it waiting",
        (
            [
                node,
                len(seconds),
                *_spread(seconds),
                f"{sum(seconds) / everything:.0%}",
                f"{waited[node] / everything:.0%}",
            ]
            for node, seconds in times.items()
        ),
    )


def _by_call(level: int, rows: Sequence[Row]) -> Iterator[str]:
    calls: dict[tuple[str, str], list[ModelCall]] = defaultdict(list)
    for row in rows:
        for call in row.calls:
            calls[call.node, call.writes].append(call)
    everything = sum(row.seconds for row in rows)
    yield f"**By call to the model, {level} at once** (medians)"
    yield ""
    yield from _table(
        "Step | It writes | Calls | First token after s | Tokens read | Reading s | Tokens written"
        " | Writing s | Share of all time",
        (
            [
                node,
                writes,
                len(some),
                _median((call.first_token for call in some), 2),
                f"{percentile((call.prompt_tokens for call in some), 50):,}",
                _median((call.reading for call in some), 2),
                f"{percentile((call.output_tokens for call in some), 50):,}",
                _median((call.writing for call in some), 2),
                f"{sum(call.work for call in some) / everything:.0%}",
            ]
            for (node, writes), some in calls.items()
        ),
    )


def _median(values: Iterable[float], digits: int = 1) -> str:
    return f"{percentile(values, 50):.{digits}f}"


def _spread(values: Iterable[float]) -> list[str]:
    known = [*values]
    return [f"{percentile(known, percent):.1f}" for percent in (50, 95, 99, 100)]


def _table(head: str, lines: Iterable[Sequence[object]]) -> Iterator[str]:
    yield f"| {head} |"
    yield "|---" * (head.count("|") + 1) + "|"
    for line in lines:
        yield "| " + " | ".join(str(cell) for cell in line) + " |"
    yield ""


def run(folder: Path, level: int, count: int) -> int:
    folder.mkdir(parents=True, exist_ok=True)
    settings = Settings.from_env()
    store, reranker = Store(settings.database), Reranker(settings)
    systems = []
    for _ in range(level):
        llm = Watched(settings)
        systems.append((Analyst(llm, store, Searcher(llm, reranker, store)), llm))
    systems[0][1].load()
    for question in warm_up():
        systems[0][0].answer(question)
    print("warm", flush=True)
    asked, started = queries()[:count], time.perf_counter()
    with (folder / f"queries-{level}.jsonl").open("w", encoding="utf-8") as file:
        done = 0

        def keep(row: Row) -> None:
            nonlocal done
            done += 1
            file.write(row.model_dump_json() + "\n")
            file.flush()
            since = time.perf_counter() - started
            print(
                f"{level} at once, {done} of {count}, {since:.0f} s, about"
                f" {since / done * (count - done):.0f} s left: {row.seconds:.1f} s,"
                f" {row.waiting:.1f} s of it waiting. {row.question} {row.error}",
                flush=True,
            )

        summary = run_level(systems, asked, keep)
    (folder / f"level-{level}.json").write_text(summary.model_dump_json(indent=2) + "\n")
    print(f"errors: {summary.errors}")
    return 0


def read_rows(folder: Path) -> list[Row]:
    rows = [
        Row.model_validate_json(line)
        for file in folder.glob("queries-*.jsonl")
        for line in file.read_text(encoding="utf-8").splitlines()
    ]
    return sorted(rows, key=lambda row: (row.level, row.number))


def tables(folder: Path) -> Iterator[str]:
    samples = folder / GRAPHICS_CARD
    lines = samples.read_text().splitlines() if samples.exists() else []
    summaries = []
    for file in sorted(folder.glob("level-*.json")):
        one = Summary.model_validate(json.loads(file.read_text()))
        one.gpu_busy, one.gpu_memory = graphics_card(lines, one.started, one.started + one.seconds)
        summaries.append(one)
    return report(read_rows(folder), summaries)


def main(arguments: Sequence[str]) -> int:
    match arguments:
        case ["run", folder, level, count]:
            return run(RESULTS / folder, int(level), int(count))
        case ["report", folder]:
            print("\n".join(tables(RESULTS / folder)))
            return 0
        case ["compare", before, after]:
            print("\n".join(compare(read_rows(RESULTS / before), read_rows(RESULTS / after))))
            return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
