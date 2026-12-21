"""The search module alone: rewrite, retrieve, rerank, grade, and at most one second pass."""

import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pytest

from analyst.config import Settings
from analyst.llm import LLM, Call, InvalidAnswer, LLMError, NotRecorded, Reply, Unavailable
from analyst.rag.graph import CANDIDATES, KEPT, Searcher, in_turn
from analyst.rag.rerank import Reranker
from analyst.store import Store
from analyst.types import SearchResult

STORE = Store(Path(__file__).parents[2] / "data" / "analyst.duckdb")
OFFLINE = Settings(ollama_url="http://127.0.0.1:9")


class Writer(LLM):
    """Returns the given queries and judgements in turn, and keeps the prompts.

    A judgement is the numbers of the passages that answer. All others get "same subject".
    The queries it adds to the first pass are the question again, unless they are given.
    """

    def __init__(
        self,
        fitting: list[list[int]],
        queries: list[list[str]] | None = None,
        first: Sequence[str] = (),
    ) -> None:
        super().__init__(OFFLINE)
        self.first = list(first)
        self.first_prompts: list[str] = []
        self.fitting, self.queries = iter(fitting), iter(queries or [])
        self.prompts: list[str] = []

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        return [[1.0] + [0.0] * 1023 for _ in texts]

    def complete(self, prompt: str, schema: type | None = None) -> Reply:  # type: ignore[type-arg]
        assert schema
        if is_first(prompt):
            self.first_prompts.append(prompt)
            asked = prompt.split("Question: ")[1].splitlines()[0]
            return Reply(schema.model_validate({"queries": self.first or [asked]}), ())  # type: ignore[attr-defined]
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


def is_first(prompt: str) -> bool:
    return prompt.startswith("You write queries") and "found nothing" not in prompt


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
    assert prompt.startswith(f"Question: {QUESTION}\nTo look for: Druzhba\n")
    assert prompt.endswith(f"The question was: {QUESTION}")
    assert "annual reports of MOL" in prompt
    assert len(result.passages) == KEPT == 12, "what fits into the context of the model"
    for number, passage in enumerate(result.passages, start=1):
        assert f"[{number}] {passage.report}, {passage.section}\n{passage.text}" in prompt
        assert any(passage.section in text and passage.text in text for text in by_question) or any(
            passage.section in text and passage.text in text for text in by_topic
        )


@pytest.mark.req("RAG-2")
def test_first_pass_searches_for_the_question_and_for_the_topic() -> None:
    assert search(Writer([[1]])).queries == [[QUESTION, TOPIC]]


@pytest.mark.req("RAG-2")
def test_first_pass_also_searches_with_the_words_a_report_would_use() -> None:
    """ "What MOL pays its bosses" stands in the note on key management remuneration."""
    writer, reranker = Writer([[1]], first=["crude oil supply diversification"]), ByLength()
    result, _ = Searcher(writer, reranker, STORE).search(QUESTION, TOPIC, "MOL", [2025])
    assert result.queries == [[QUESTION, TOPIC, "crude oil supply diversification"]]
    assert len(reranker.given) == 3
    (prompt,) = writer.first_prompts
    assert f"Question: {QUESTION}" in prompt
    assert "MOL" in prompt


@pytest.mark.req("RAG-2", "GR-7")
def test_first_pass_goes_on_without_the_words_of_the_model() -> None:
    class NoQueries(Writer):
        def complete(self, prompt: str, schema: type | None = None) -> Reply:  # type: ignore[type-arg]
            if is_first(prompt):
                raise InvalidAnswer("no valid Queries", (CALL,))
            return super().complete(prompt, schema)

    result, calls = Searcher(NoQueries([[1]]), ByLength(), STORE).search(
        QUESTION, TOPIC, "MOL", [2025]
    )
    assert (result.failed, len(result.found), len(calls)) == ("", 1, 2)


@pytest.mark.req("RAG-1")
@pytest.mark.parametrize(
    ("question", "topic", "query"), [("", "dividend", "dividend"), ("Dividend?", "", "Dividend?")]
)
def test_question_or_topic_alone_is_enough(question: str, topic: str, query: str) -> None:
    assert search(Writer([[1]]), question, topic).queries == [[query]]


@pytest.mark.req("RAG-3")
@pytest.mark.parametrize("years", [(2025,), (2024, 2025)])
def test_only_the_reports_of_the_step_are_searched(years: tuple[int, ...]) -> None:
    reranker = ByLength()
    result, _ = Searcher(Writer([[1]]), reranker, STORE).search(QUESTION, TOPIC, "MOL", years)
    given = [(query, len(texts)) for query, texts in reranker.given]
    each = [(query, CANDIDATES) for query in (QUESTION, TOPIC) for _ in years]
    assert given == each, "one list for each query and year"
    assert {p.company for p in result.passages} == {"MOL"}
    assert {p.year for p in result.passages} == set(years), "each of the years has its place"


@pytest.mark.req("RAG-4")
def test_second_pass_has_another_query_and_other_passages() -> None:
    writer, reranker = Writer([[], [2]], [["Druzhba pipeline"]]), ByLength()
    result, _ = Searcher(writer, reranker, STORE).search(QUESTION, TOPIC, "MOL", [2025])
    ((query, texts),) = reranker.given[2:]
    assert (query, len(texts)) == ("Druzhba pipeline", CANDIDATES), "as many new ones as before"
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


CALL = Call("", "", 0, 0, 1, 0, 0, replayed=True)


@pytest.mark.req("GR-3", "GR-7")
@pytest.mark.parametrize(
    "error", [InvalidAnswer("no valid answer", (CALL, CALL)), Unavailable("no server")]
)
@pytest.mark.parametrize("works", [0, 1, 2])
def test_what_fails_on_the_way_does_not_lose_the_rest(works: int, error: LLMError) -> None:
    """The first judgement, the second query, or the second judgement."""

    class Fails(Writer):
        def complete(self, prompt: str, schema: type | None = None) -> Reply:  # type: ignore[type-arg]
            if len(self.prompts) == works and not is_first(prompt):
                raise error
            return super().complete(prompt, schema)

    result, calls = Searcher(Fails([[], []], [["pipeline"]]), ByLength(), STORE).search(
        "", "crude", "MOL", [2025]
    )
    assert result.failed == str(error)
    assert result.found == []
    assert len(result.passages) == (2 * KEPT if works == 2 else KEPT)
    assert len(calls) == works + len(getattr(error, "calls", ()))


@pytest.mark.req("GR-7")
def test_search_without_vectors_fails_and_a_missing_recording_is_an_error() -> None:
    class NoVectors(Writer):
        def embed(self, texts: Sequence[str]) -> list[list[float]]:
            raise InvalidAnswer("1 texts, 0 vectors")

    assert search(NoVectors([])).failed == "1 texts, 0 vectors"

    class Unrecorded(Writer):
        def embed(self, texts: Sequence[str]) -> list[list[float]]:
            raise NotRecorded("never recorded")

    with pytest.raises(NotRecorded):
        search(Unrecorded([]))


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
    lower = a.model_copy(update={"rerank_score": -1.0})
    assert in_turn([[a, b], [lower]], 5) == [a, b], "with the score of its best place"
