"""Puts the nodes together."""

import time
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from typing import Any, cast

from langchain_core.runnables import RunnableConfig
from langchain_core.runnables.graph import Graph
from langgraph.graph import END, START, StateGraph
from langgraph.types import StreamMode

from analyst.graph.nodes import Nodes, timed
from analyst.graph.routing import after_verify, next_node
from analyst.graph.state import State
from analyst.llm import LLM
from analyst.plans import MAX_STEPS
from analyst.rag.graph import Searcher
from analyst.rag.rerank import Reranker
from analyst.ratios import RATIOS
from analyst.store import Store

# Every line of a formula is looked up on its own: at most 4 results with 13 lines (plans.py), and
# some room for the same lines in another year.
FORMULA = 80
# The longest way through the graph: every step is a ratio with the most inputs, and a formula.
MAX_NODES = 10 + MAX_STEPS * (1 + max(len(ratio.inputs) for ratio in RATIOS.values())) + FORMULA


@dataclass(frozen=True)
class Event:
    """A step that begins, or ends with the state after it."""

    node: str
    inside: bool  # a step of the search, which has a graph of its own
    seconds: float | None = None  # None while it is running
    state: Mapping[str, Any] | None = None


class Analyst:
    """Answers questions. The page, the evaluation and the load test all use this class."""

    def __init__(self, llm: LLM, store: Store, searcher: Searcher | None = None) -> None:
        searcher = searcher or Searcher(llm, Reranker(llm.settings), store)
        nodes = Nodes(llm, store, searcher)
        graph = StateGraph(State)
        for node in (
            nodes.plan,
            nodes.facts,
            nodes.calculate,
            nodes.research,
            nodes.synthesise,
            nodes.verify,
        ):
            graph.add_node(node.__name__, cast(Any, timed(node)))
        graph.add_edge(START, "plan")
        # The targets are named so that LangGraph can draw the graph.
        steps = ["facts", "calculate", "research"]
        graph.add_conditional_edges("plan", next_node, [*steps, "synthesise", END])
        for name in steps:
            graph.add_conditional_edges(name, next_node, [*steps, "synthesise"])
        graph.add_edge("synthesise", "verify")
        graph.add_conditional_edges("verify", after_verify, ["synthesise", END])
        self._graph = graph.compile()

    def picture(self) -> Graph:
        """The nodes and all ways between them, for example for `draw_mermaid()`."""
        return self._graph.get_graph()

    def stream(self, question: str) -> Iterator[tuple[str, State]]:
        """Yield the name of each node when it is done, with the state after it."""
        for event in self.watch(question):
            if event.state is not None and not event.inside:
                yield event.node, cast(State, event.state)

    def watch(self, question: str) -> Iterator[Event]:
        """Yield every step when it begins and when it is done, also those of the search."""
        start: State = {"question": question}
        limits: RunnableConfig = {"recursion_limit": MAX_NODES}
        modes: list[StreamMode] = ["tasks", "values"]
        begun: dict[tuple[str, ...], tuple[str, float]] = {}  # the open step of each graph
        stream = self._graph.stream(start, limits, stream_mode=modes, subgraphs=True)
        for graph, mode, chunk in cast(Iterator[tuple[tuple[str, ...], str, Any]], stream):
            if mode == "tasks" and "result" not in chunk:
                begun[graph] = chunk["name"], time.perf_counter()
                yield Event(chunk["name"], bool(graph))
            elif mode == "values" and graph in begun:
                node, since = begun.pop(graph)
                yield Event(node, bool(graph), time.perf_counter() - since, chunk)

    def answer(self, question: str) -> State:
        """Return the final state: answer, plan, results and timings."""
        *_, (_, state) = self.stream(question)
        return state
