"""The search module alone: rewrite, retrieve, rerank, grade, and at most one second pass."""

import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pytest

from analyst.config import Settings
from analyst.llm import LLM, Call, InvalidAnswer, Reply
from analyst.rag.graph import CANDIDATES, KEPT, Searcher, in_turn
from analyst.rag.rerank import Reranker
from analyst.store import Store
from analyst.types import SearchResult

STORE = Store(Path(__file__).parents[2] / "data" / "analyst.duckdb")
OFFLINE = Settings(ollama_url="http://127.0.0.1:9")


class Writer(LLM):
    """Returns the given queries and judgements in turn, and keeps the prompts.

    A judgement is the numbers of the passages that answer. All others get "same subject".
    """

    def __init__(self, fitting: list[list[int]], queries: list[list[str]] | None = None) -> None:
        super().__init__(OFFLINE)
        self.fitting, self.queries = iter(fitting), iter(queries or [])
        self.prompts: list[str] = []

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        return [[1.0] + [0.0] * 1023 for _ in texts]

    def complete(self, prompt: str, schema: type | None = None) -> Reply:  # type: ignore[type-arg]
        assert schema
        self.prompts.append(prompt)
        fields = schema.model_json_schema()["properties"]  # type: ignore[attr-defined]
        answer: dict[str, Any]
        if "queries" in fields:
            answer = {"queries": next(self.queries)}
        else:
            chosen = {f"passage_{number}" for number in next(self.fitting)}
            assert chosen <= set(fields)
            answer = {name: "answers" if name in chosen else "same subject" for name in fields}
        call = Call("", "", 0, 0, 1, 0, 0, replayed=True)
        return Reply(schema.model_validate(answer), (call,))  # type: ignore[attr-defined]


class ByLength(Reranker):
    """Puts the longest passage first, so that the order is known. Keeps what it was given."""

    def __init__(self) -> None:
        super().__init__(OFFLINE)
        self.given: list[tuple[str, Sequence[str]]] = []

    def scores(self, query: str, texts: Sequence[str]) -> list[float]:
        self.given.append((query, texts))
        return [float(len(text)) for text in texts]


QUESTION = "Is MOL dependent on Russian crude?"
TOPIC = "reliance on Russian crude; cost of switching"


def search(
    writer: LLM, question: str = QUESTION, topic: str = TOPIC, years: Sequence[int] = (2025,)
) -> SearchResult:
    result, _ = Searcher(writer, ByLength(), STORE).search(question, topic, "MOL", years)
    return result


@pytest.mark.req("RAG-1")
def test_module_does_not_need_the_main_graph() -> None:
    code = (
        "import sys, analyst.rag.graph;"
        " sys.exit(any(name.startswith('analyst.graph') for name in sys.modules))"
    )
    assert subprocess.run([sys.executable, "-c", code]).returncode == 0


@pytest.mark.req("RAG-2", "RAG-5")
def test_one_pass_returns_judged_passages_with_both_scores() -> None:
    writer = Writer([[1, 3]])
    result = search(writer)
    assert len(writer.prompts) == 1, "one call for all passages"
    assert [p.grade for p in result.passages[:3]] == ["answers", "same subject", "answers"]
    assert result.found == [result.passages[0], result.passages[2]]
    first = result.passages[0]
    assert first.text
    assert first.page_pdf > 0
    assert -1 <= first.score <= 1
    assert first.rerank_score == max(p.rerank_score or 0 for p in result.passages)


@pytest.mark.req("RAG-2", "RAG-6")
def test_each_node_gets_what_it_needs() -> None:
    """Otherwise only recorded answers would notice, and a new recording would hide it."""
    writer, reranker = Writer([[1]]), ByLength()
    result, _ = Searcher(writer, reranker, STORE).search(QUESTION, "Druzhba", "MOL", [2025])
    assert [query for query, _ in reranker.given] == [QUESTION, "Druzhba"]
    (_, by_question), (_, by_topic) = reranker.given
    assert len(by_question) == len(by_topic) == CANDIDATES
    assert "Druzhba" in by_topic[0], "all vectors are the same here, so the words decide"
    (prompt,) = writer.prompts
    assert QUESTION in prompt
    assert "Druzhba" in prompt
    for passage in result.passages:
        assert passage.text in prompt
        assert any(passage.section in text and passage.text in text for text in by_question) or any(
            passage.section in text and passage.text in text for text in by_topic
        )


@pytest.mark.req("RAG-2")
def test_first_pass_searches_for_the_question_and_for_the_topic() -> None:
    assert search(Writer([[1]])).queries == [[QUESTION, TOPIC]]


@pytest.mark.req("RAG-1")
@pytest.mark.parametrize(
    ("question", "topic", "query"), [("", "dividend", "dividend"), ("Dividend?", "", "Dividend?")]
)
def test_question_or_topic_alone_is_enough(question: str, topic: str, query: str) -> None:
    assert search(Writer([[1]]), question, topic).queries == [[query]]


@pytest.mark.req("RAG-3")
@pytest.mark.parametrize("years", [(2025,), (2024, 2025)])
def test_only_the_reports_of_the_step_are_searched(years: tuple[int, ...]) -> None:
    result = search(Writer([[1]]), years=years)
    assert {p.company for p in result.passages} == {"MOL"}
    assert {p.year for p in result.passages} == set(years), "each of the years has its place"


@pytest.mark.req("RAG-4")
def test_second_pass_has_another_query_and_other_passages() -> None:
    writer = Writer([[], [2]], [["Druzhba pipeline"]])
    result = search(writer)
    assert result.queries == [[QUESTION, TOPIC], ["Druzhba pipeline"]]
    assert TOPIC in writer.prompts[1].split("nothing")[-1], "it is told what did not work"
    assert f"Question: {QUESTION}" in writer.prompts[1]
    ids = [p.id for p in result.passages]
    assert len(ids) == len(set(ids)) == 2 * KEPT, "what was rejected is kept, and not judged again"
    assert {p.grade for p in result.passages[:KEPT]} == {"same subject"}
    assert result.found == [result.passages[KEPT + 1]]


@pytest.mark.req("RAG-4")
def test_no_evidence_after_two_passes_and_never_a_third() -> None:
    result = search(Writer([[], [], [1]], [["Druzhba pipeline"], ["never"]]))
    assert len(result.queries) == 2
    assert result.found == []
    assert result.passages, "what was looked at can still be shown"


@pytest.mark.req("RAG-4")
@pytest.mark.parametrize("again", ["Russian crude", "the RUSSIAN crudes?"])
def test_same_query_again_is_not_searched(again: str) -> None:
    result = search(Writer([[], [1]], [[again, "Druzhba"]]), "", "Russian crude")
    assert result.queries == [["Russian crude"], ["Druzhba"]]


@pytest.mark.req("RAG-4")
def test_without_another_query_there_is_no_second_pass() -> None:
    result = search(Writer([[], [1]], [["russian crudes"]]), "", "Russian crude")
    assert result.queries == [["Russian crude"]]
    assert result.found == []


@pytest.mark.req("RAG-4")
def test_without_a_valid_query_there_is_no_second_pass() -> None:
    class Silent(Writer):
        def complete(self, prompt: str, schema: type | None = None) -> Reply:  # type: ignore[type-arg]
            assert schema
            if "queries" in schema.model_json_schema()["properties"]:  # type: ignore[attr-defined]
                raise InvalidAnswer("no valid queries after two attempts")
            return super().complete(prompt, schema)

    result = search(Silent([[], [1]]))
    assert (len(result.queries), result.found) == (1, [])


@pytest.mark.req("GR-3", "GR-7")
@pytest.mark.parametrize("judged", [[], [[]]])
def test_without_a_valid_judgement_the_rest_is_kept(judged: list[list[int]]) -> None:
    """In the first pass or in the second: the time and the passages must not be lost."""

    class Fails(Writer):
        def complete(self, prompt: str, schema: type | None = None) -> Reply:  # type: ignore[type-arg]
            try:
                return super().complete(prompt, schema)
            except StopIteration:
                call = Call("", "", 0, 0, 1, 0, 0, replayed=True)
                raise InvalidAnswer("no valid verdicts after two attempts", (call, call)) from None

    writer = Fails(judged, [["pipeline"]])
    result, calls = Searcher(writer, ByLength(), STORE).search("", "crude", "MOL", [2025])
    assert result.failed
    assert result.found == []
    assert len(result.passages) == KEPT * (len(judged) + 1)
    assert {p.grade for p in result.passages[-KEPT:]} == {None}
    assert len(calls) == 2 * len(judged) + 2


def test_time_in_the_model_is_counted() -> None:
    writer = Writer([[], [1]], [["pipeline"]])
    _, calls = Searcher(writer, ByLength(), STORE).search("", "crude", "MOL", [2025])
    assert len(calls) == 3


def test_company_without_passages_ends_without_evidence() -> None:
    writer = Writer([], [["pipeline"]])
    result, _ = Searcher(writer, ByLength(), STORE).search("", "crude", "OMV", [2025])
    assert (result.passages, len(result.queries)) == ([], 2)


@pytest.mark.req("RAG-2")
def test_lists_take_turns_and_no_passage_comes_twice() -> None:
    a, b, c, d = search(Writer([[1]])).passages[:4]
    assert in_turn([[a, b, c], [b, d]], 3) == [a, b, d]
    assert in_turn([[a, b], []], 5) == [a, b]
