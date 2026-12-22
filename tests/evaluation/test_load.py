"""The load test, on a stand-in for the model with one slot and known times."""

import json
import threading
import time
from collections.abc import Iterator
from contextlib import suppress
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

import pytest

from analyst.config import Settings
from analyst.graph.build import Event
from analyst.llm import InvalidAnswer
from analyst.plans import Draft, Formula
from analyst.rag.graph import Queries
from evaluation.load import (
    KINDS,
    ModelCall,
    NodeTime,
    Query,
    Row,
    Summary,
    Watched,
    compare,
    graphics_card,
    percentile,
    queries,
    report,
    run_level,
    warm_up,
)
from evaluation.questions import load as evaluation_questions

READING, WRITING = 0.05, 0.15  # long enough that a busy machine does not blur them
DRAFT = json.dumps(
    {"period": "", "other_companies": [], "steps": [{"asks": "-", "kind": "outside"}]}
)


@pytest.fixture
def server() -> Iterator[str]:
    """Works on one request at a time, and counts the waiting in its total, as Ollama does."""
    slot = threading.Lock()

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            arrived = time.perf_counter()
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            with slot:
                time.sleep(READING + WRITING)
            written = {"Queries": '{"queries": ["a"]}', "Draft": DRAFT, "Formula": "{"}
            title = body["format"]["title"]
            answer = {
                "message": {"content": written[title]},
                "done_reason": "length" if title == "Formula" else "stop",
                "total_duration": (time.perf_counter() - arrived) * 1e9,
                "load_duration": 0,
                "prompt_eval_duration": READING * 1e9,
                "eval_duration": WRITING * 1e9,
                "prompt_eval_count": 100,
                "eval_count": 6,
            }
            self.send_response(200)
            self.end_headers()
            self.wfile.write(json.dumps(answer).encode())

        def log_message(self, *args: Any) -> None:
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()


class Fake:
    """Two steps: one that asks the model twice, and one that only calculates."""

    def __init__(self, llm: Watched) -> None:
        self.llm = llm

    def watch(self, question: str) -> Iterator[Event]:
        if question == "broken":
            raise RuntimeError("no such line")
        yield Event("plan", inside=False)
        if question == "too long":  # the app says so in its answer and goes on
            with suppress(InvalidAnswer):
                self.llm.complete("no plan", Formula)
        started = time.perf_counter()
        self.llm.complete("plan it", Draft)
        self.llm.complete("words", Queries)
        yield Event("plan", False, time.perf_counter() - started, {})
        yield Event("facts", False, 0.01, {})


def level(url: str, workers: int, questions: list[str]) -> tuple[list[Row], Summary]:
    llms = [Watched(Settings(ollama_url=url)) for _ in range(workers)]
    asked = [Query(number=n, kind="figure", question=q) for n, q in enumerate(questions, 1)]
    rows: list[Row] = []
    summary = run_level([(Fake(llm), llm) for llm in llms], asked, rows.append)
    return rows, summary


@pytest.mark.req("LT-3", "LT-4")
def test_alone_nothing_waits_and_the_time_is_split(server: str) -> None:
    rows, summary = level(server, 1, ["a", "b", "c"])
    assert [row.question for row in rows] == ["a", "b", "c"]
    for row in rows:
        assert row.waiting == pytest.approx(0, abs=0.1)
        assert [(call.node, call.reading, call.writing) for call in row.calls] == [
            ("plan", READING, WRITING),
            ("rewrite", READING, WRITING),
        ]
        assert row.service == pytest.approx(2 * (READING + WRITING), abs=0.19)
        assert row.calls[0].first_token == pytest.approx(READING, abs=0.1)
    assert (summary.level, summary.queries, summary.errors) == (1, 3, 0)
    assert summary.seconds == pytest.approx(sum(row.seconds for row in rows), abs=0.2)


@pytest.mark.req("LT-3")
def test_with_three_at_once_the_service_stays_and_the_waiting_grows(server: str) -> None:
    rows, summary = level(server, 3, [f"q{n}" for n in range(12)])
    assert sorted(row.number for row in rows) == list(range(1, 13)), "each once"
    inner = [row for row in rows if 3 < row.number < 10]  # all three workers are busy
    for row in inner:
        assert row.service == pytest.approx(2 * (READING + WRITING), abs=0.19)
        assert row.waiting == pytest.approx(4 * (READING + WRITING), abs=0.3), "two others, twice"
    assert summary.level == 3
    assert summary.seconds == pytest.approx(12 * 2 * (READING + WRITING), rel=0.3), "one slot"


@pytest.mark.req("LT-4")
def test_error_is_counted_and_the_others_go_on(server: str) -> None:
    rows, summary = level(server, 2, ["a", "broken", "c"])
    assert {row.question: row.error for row in rows} == {
        "a": "",
        "broken": "RuntimeError: no such line",
        "c": "",
    }
    assert summary.errors == 1


@pytest.mark.req("LT-4")
def test_error_that_the_app_deals_with_itself_is_counted_too(server: str) -> None:
    rows, summary = level(server, 1, ["a", "too long"])
    assert [row.error for row in rows] == ["", "InvalidAnswer: answer cut off after 6 tokens"]
    assert [call.valid for call in rows[1].calls] == [False, True, True]
    assert rows[1].service == pytest.approx(3 * (READING + WRITING), abs=0.19), "it took time"
    assert summary.errors == 1


@pytest.mark.req("LT-4")
def test_graphics_card_is_judged_by_the_samples_of_the_level_only() -> None:
    lines = [
        "2026/12/22 11:00:00.000, 10, 900",
        "2026/12/22 11:00:01.000, 80, 7000",
        "2026/12/22 11:00:02.500, 100, 7100",
        "2026/12/22 11:00:09.000, 5, 9000",
        "2026/12/22 11:0",
    ]
    start = datetime(2026, 12, 22, 11, 0, 1, tzinfo=UTC).timestamp()  # the clock of a container
    assert graphics_card(lines, start, start + 2) == (90, 7100)
    assert graphics_card(lines, start + 100, start + 200) == (None, None)


@pytest.mark.req("LT-4")
def test_percentile_is_a_measured_value() -> None:
    values = [float(n) for n in range(200, 0, -1)]
    assert [percentile(values, p) for p in (50, 95, 99, 100)] == [100, 190, 198, 200]
    assert percentile([7.0], 99) == 7


@pytest.mark.req("LT-1", "LT-2")
def test_two_hundred_different_queries_of_every_kind() -> None:
    asked = queries()
    texts = [query.question for query in asked]
    assert len(set(texts)) == len(asked) == 200
    assert {kind: sum(q.kind == kind for q in asked) for kind in KINDS} == KINDS
    assert asked == queries(), "the same each time, in the same order"
    assert not {*texts} & {q.question for q in evaluation_questions()}
    assert not {*texts} & {*warm_up()}, "warming up does not count"
    first = {query.kind for query in asked[:50]}
    assert first == set(KINDS), "mixed, so that no kind has the machine for itself"


def row(number: int, level: int, seconds: float, waiting: float, answer: str = "x") -> Row:
    call = ModelCall(
        node="plan", seconds=seconds - 0.5, waiting=waiting, first_token=waiting + 0.5,
        reading=0.5, writing=seconds - 1 - waiting, prompt_tokens=10, output_tokens=5,
        loading=0, valid=True,
    )  # fmt: skip
    return Row(
        level=level,
        number=number,
        kind="figure",
        question=f"q{number}",
        seconds=seconds,
        nodes=[NodeTime(node="plan", seconds=seconds - 0.5), NodeTime(node="facts", seconds=0.25)],
        calls=[call],
        answer=answer,
    )


@pytest.mark.req("LT-3", "LT-4")
def test_report_has_every_measure() -> None:
    rows = [row(n, 1, seconds, 0) for n, seconds in enumerate((3.0, 4.0, 5.0, 99.0), 1)]
    rows += [row(n, 2, 12.0 + n, 10, "x" if n < 3 else "other") for n in (1, 2, 3)]
    summaries = [
        Summary(level=1, queries=4, errors=0, seconds=111, gpu_busy=90, gpu_memory=8000),
        Summary(level=2, queries=3, errors=0, seconds=30),
    ]
    text = "\n".join(report(rows, summaries))
    assert "| 1 | 4 | 0 | 4.0 | 99.0 | 99.0 | 99.0 | 2.2 |" in text, (
        "p50, p95, p99, longest, an hour"[:0]
    )
    assert "| 2 | 3 | 0 | 14.0 | 15.0 | 15.0 | 15.0 | 6.0 |" in text
    assert "the same 3 queries at every level" in text, "level 1 has one more"
    assert "| 1 | 4.0 | 5.0 | 0.0 | 4.0 |" in text, "median, longest, waiting, work"
    assert "| 2 | 14.0 | 15.0 | 10.0 | 4.0 |" in text
    assert "| 1 | 90% | 8,000 MiB |" in text
    assert "| 2 | not measured | not measured |" in text
    assert "At 2 at once, 2 of 3 answers are word for word those of one at a time." in text


@pytest.mark.req("LT-5")
def test_before_and_after_are_compared_on_the_same_queries() -> None:
    before = [row(n, 1, 9.0, 0) for n in (1, 2, 3)] + [row(1, 2, 20.0, 10), row(2, 2, 40.0, 30)]
    after = [row(1, 1, 9.0, 0), row(2, 1, 9.0, 0, "other")]
    after += [row(1, 2, 12.0, 2), row(2, 2, 18.0, 5)]
    lines = [*compare(before, after)]
    assert "| 1 | 2 | 9.0 → 9.0 | 9.0 → 9.0 | 9.0 → 9.0 | 0.0 → 0.0 | 1 of 2 |" in lines
    assert "| 2 | 2 | 20.0 → 12.0 | 40.0 → 18.0 | 40.0 → 18.0 | 10.0 → 2.0 | 2 of 2 |" in lines
    assert "| 2 | figure | 2 | 20.0 → 12.0 |" in lines, "a mix hides which kind gains"
