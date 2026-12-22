"""The search module: a graph of its own that judges what it finds.

    rewrite -> retrieve -> rerank -> grade -> done, or once more from the start

It knows nothing of the main graph and can be used without it.
"""

import operator
from collections.abc import Callable, Iterable, Iterator, Sequence
from itertools import chain, zip_longest
from typing import Annotated, Any, TypedDict, cast

from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, Field, create_model

from analyst.llm import LLM, Call, InvalidAnswer, Unavailable
from analyst.rag import prompts
from analyst.rag.rerank import Reranker
from analyst.rag.search import search, terms
from analyst.store import Store
from analyst.types import Grade, Passage, SearchResult

PASSES = 2
QUERIES = 3  # the most that the language model writes for the second pass
CANDIDATES = 20  # passages for each query and year that the reranker reads
KEPT = 12  # passages for each pass that the language model judges, all in one call


class SearchState(TypedDict, total=False):
    question: str
    topic: str
    company: str
    years: Sequence[int]
    queries: Annotated[list[list[str]], operator.add]  # of each pass
    candidates: list[tuple[str, list[Passage]]]  # for each query and year
    chosen: list[Passage]  # of this pass
    passages: Annotated[list[Passage], operator.add]  # judged, of all passes
    failed: str  # why the search could not be finished
    calls: Annotated[list[Call], operator.add]


class Queries(BaseModel):
    queries: list[str] = Field(min_length=1, max_length=QUERIES)


def verdicts(count: int) -> type[BaseModel]:
    """One field for each passage, so that none can be left out or invented."""
    fields: Any = {f"passage_{number}": (Grade, ...) for number in range(1, count + 1)}
    return cast(type[BaseModel], create_model("Verdicts", **fields))


class Searcher:
    def __init__(self, llm: LLM, reranker: Reranker, store: Store) -> None:
        self._llm = llm
        self._reranker = reranker
        self._store = store
        graph = StateGraph(SearchState)
        for node in (self.rewrite, self.retrieve, self.rerank, self.grade):
            graph.add_node(node.__name__, cast(Any, or_failed(node)))
        graph.add_edge(START, "rewrite")
        graph.add_conditional_edges("rewrite", after_rewrite, ["retrieve", END])
        graph.add_conditional_edges("retrieve", unless_failed("rerank"), ["rerank", END])
        graph.add_conditional_edges("rerank", unless_failed("grade"), ["grade", END])
        graph.add_conditional_edges("grade", after_grade, ["rewrite", END])
        self._graph = graph.compile()

    def search(
        self, question: str, topic: str, company: str, years: Sequence[int]
    ) -> tuple[SearchResult, tuple[Call, ...]]:
        """Look for a topic in the reports of a company. The question says what it is for."""
        start: SearchState = self.start(question, topic, company, years)
        state = cast(SearchState, self._graph.invoke(start))
        result = SearchResult(
            company=company,
            years=tuple(years),
            topic=topic,
            queries=[queries for queries in state["queries"] if queries],
            passages=state.get("passages", []),
            failed=state.get("failed", ""),
        )
        return result, tuple(state["calls"])

    @staticmethod
    def start(question: str, topic: str, company: str, years: Sequence[int]) -> SearchState:
        return {"question": question, "topic": topic, "company": company, "years": years}

    def rewrite(self, state: SearchState) -> SearchState:
        """Say what to search for: the question, the topic of the plan, and other words for them.

        People do not ask in the words of a report. The model adds the terms a report would use,
        and quite different ones for the second pass.
        """
        earlier = state.get("queries", [])
        asked = state["question"] or state["topic"]
        prompt = prompts.rewrite(asked, state["company"], state["years"], earlier)
        if not earlier:
            own = list(new([state["question"], state["topic"]], []))
            try:
                reply = self._llm.complete(prompt, Queries) if own else None
            except InvalidAnswer as error:
                return {"queries": [own], "calls": [*error.calls]}
            if not reply:
                return {"queries": [own], "calls": []}
            return {"queries": [[*own, *new(reply.value.queries, [own])]], "calls": [*reply.calls]}
        reply = self._llm.complete(prompt, Queries)
        return {"queries": [list(new(reply.value.queries, earlier))], "calls": [*reply.calls]}

    def retrieve(self, state: SearchState) -> SearchState:
        """Search for each query in the report of each year, so that no year is left out."""
        seen = {passage.id for passage in state.get("passages", [])}
        found = [
            (query, search(
                self._store, self._llm, query, state["company"], [year], CANDIDATES, seen
            ))
            for query in state["queries"][-1]
            for year in state["years"]
        ]  # fmt: skip
        return {"candidates": found}

    def rerank(self, state: SearchState) -> SearchState:
        """Read every candidate with its query, and keep the best ones of each list in turn."""
        lists = []
        for query, passages in state["candidates"]:
            scores = self._reranker.scores(query, [f"{p.section}\n{p.text}" for p in passages])
            scored = [
                p.model_copy(update={"rerank_score": score})
                for p, score in zip(passages, scores, strict=True)
            ]
            lists.append(sorted(scored, key=lambda p: (-(p.rerank_score or 0), p.id)))
        return {"chosen": in_turn(lists, KEPT)}

    def grade(self, state: SearchState) -> SearchState:
        """Let the language model say which passages answer the question, all in one call."""
        chosen = state["chosen"]
        if not chosen:
            return {"calls": []}
        about = (state["question"] or state["topic"], state["topic"], state["company"])
        try:
            reply = self._llm.complete(prompts.grade(*about, chosen), verdicts(len(chosen)))
        except (InvalidAnswer, Unavailable) as error:
            return {"passages": chosen, **failure(error)}
        grades = reply.value.model_dump().values()
        judged = [p.model_copy(update={"grade": g}) for p, g in zip(chosen, grades, strict=True)]
        return {"passages": judged, "calls": [*reply.calls]}


def failure(error: InvalidAnswer | Unavailable) -> SearchState:
    calls = error.calls if isinstance(error, InvalidAnswer) else ()
    return {"failed": str(error), "calls": [*calls]}


def or_failed(node: Callable[[SearchState], SearchState]) -> Callable[[SearchState], SearchState]:
    """Keep the reason in the state if a model cannot be used. What was done so far stays there."""

    def run(state: SearchState) -> SearchState:
        try:
            return node(state)
        except (InvalidAnswer, Unavailable) as error:
            return failure(error)

    return run


def unless_failed(following: str) -> Callable[[SearchState], str]:
    return lambda state: END if state.get("failed") else following


def after_rewrite(state: SearchState) -> str:
    """Stop if there is no new query for the second pass."""
    return END if state.get("failed") or not state["queries"][-1] else "retrieve"


def after_grade(state: SearchState) -> str:
    """Try once more if nothing fits."""
    if state.get("failed"):
        return END
    found = any(passage.grade == "answers" for passage in state.get("passages", []))
    return END if found or len(state["queries"]) >= PASSES else "rewrite"


def new(queries: Iterable[str], earlier: Iterable[Sequence[str]]) -> Iterator[str]:
    """Leave out queries with the same words as an earlier one."""
    known = {frozenset(terms(query)) for queries_ in earlier for query in queries_}
    for query in queries:
        words = frozenset(terms(query))
        if words and words not in known:
            known.add(words)
            yield query


def in_turn(lists: Sequence[Sequence[Passage]], limit: int) -> list[Passage]:
    """The first of each list, then the second of each, and so on, each passage once."""
    kept: dict[str, Passage] = {}
    for passage in chain.from_iterable(zip_longest(*lists)):
        if passage and len(kept) < limit:
            kept.setdefault(passage.id, passage)
    return list(kept.values())
