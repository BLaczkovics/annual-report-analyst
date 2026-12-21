"""The baseline is plain, but it has everything the agent has."""

import re
from typing import Any

import pytest

from analyst.config import Settings
from analyst.llm import LLM
from analyst.store import Store
from evaluation.answers import Watched, run
from evaluation.baseline import KEPT, Baseline, similarity
from evaluation.questions import load

STORE = Store(Settings().database)


class Fake(Watched):
    """Answers without a server. Every text has the same vector, so only words decide."""

    def __init__(self, loading: float = 0) -> None:
        super().__init__(Settings())
        self.prompts: list[str] = []
        self.loading = loading

    def _request(self, path: str, body: dict[str, Any]) -> dict[str, Any]:
        times = {"total_duration": 2e9, "load_duration": self.loading * 1e9}
        if path == "/api/embed":
            return times | {"embeddings": [[1.0] * 1024] * len(body["input"])}
        self.prompts.append(body["messages"][0]["content"])
        reply = {"message": {"content": "An answer."}, "done_reason": "stop"}
        return times | reply | {"eval_duration": 1e9, "eval_count": 5, "prompt_eval_count": 100}


@pytest.fixture
def llm(monkeypatch: pytest.MonkeyPatch) -> Fake:
    fake = Fake()
    monkeypatch.setattr(
        LLM, "_send", lambda self, method, path, body=None: self._request(path, body)
    )
    return fake


@pytest.mark.req("EV-6")
def test_one_search_and_one_call(llm: Fake) -> None:
    text, passages, calls = Baseline(llm, STORE).answer("MOL balance sheet total assets 2025")
    assert (text, len(passages), len(calls)) == ("An answer.", KEPT, 1)
    (prompt,) = llm.prompts
    assert all(passage.text in prompt for passage in passages)
    assert "MOL annual report 2025 > consolidated balance sheet" in prompt


@pytest.mark.req("EV-6")
def test_every_page_with_a_statement_can_be_found(llm: Fake) -> None:
    """Otherwise the baseline would lose every question about figures without a fair chance."""
    pages = {(p.report, p.page_pdf) for p in Baseline(llm, STORE)._statements}
    titles = {"mol": "MOL", "mvm": "MVM"}
    expected = {
        (f"{titles[report[:3]]} annual report {report[4:]}", page)
        for report, page in STORE.statement_pages()
    }
    assert expected <= pages


@pytest.mark.req("EV-6")
def test_no_passage_of_a_statement_is_only_the_header_of_its_page(llm: Fake) -> None:
    """Six of 45 were, in the first run. They took the place of passages with figures."""
    for passage in Baseline(llm, STORE)._statements:
        figures = re.findall(r"\(?-?\d[\d,]*\d\)?$", passage.text, re.MULTILINE)
        assert figures, passage.id
        assert "Részvénytársaság" not in passage.text, passage.id


@pytest.mark.req("EV-8")
def test_both_systems_answer_every_question_in_every_run(
    llm: Fake, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("evaluation.answers.ask_agent", lambda analyst, question: ("Yes.", []))
    questions = load()[:2]
    entries = list(run(llm, STORE, questions, runs=3))
    assert len(entries) == 2 * 2 * 3
    assert {(e["system"], e["run"], e["question"]) for e in entries} == {
        (system, number, question.number)
        for system in ("agent", "baseline")
        for number in (1, 2, 3)
        for question in questions
    }
    last = entries[-1]
    assert (last["calls"], last["prompt_tokens"], last["model_seconds"]) == (1, 100, 4.0)
    assert not last["loaded_again"]


@pytest.mark.req("EV-8")
def test_answer_that_had_to_wait_for_a_model_is_marked(llm: Fake) -> None:
    llm.loading = 4
    entries = [e for e in run(llm, STORE, load()[:1], runs=1) if e["system"] == "baseline"]
    assert entries[0]["loaded_again"]


def test_similarity_ignores_the_length_of_the_vectors() -> None:
    assert similarity([1, 0], [5, 0]) == 1
    assert similarity([1, 0], [0, 2]) == 0
