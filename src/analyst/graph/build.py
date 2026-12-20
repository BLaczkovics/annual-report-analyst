"""Puts the nodes together."""

from collections.abc import Iterator
from typing import Any, cast

from langchain_core.runnables import RunnableConfig
from langgraph.graph import START, StateGraph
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

# The longest way through the graph: every step is a ratio with the most inputs.
MAX_NODES = 10 + MAX_STEPS * (1 + max(len(ratio.inputs) for ratio in RATIOS.values()))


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
        for name in ("plan", "facts", "calculate", "research"):
            graph.add_conditional_edges(name, next_node)
        graph.add_edge("synthesise", "verify")
        graph.add_conditional_edges("verify", after_verify)
        self._graph = graph.compile()

    def stream(self, question: str) -> Iterator[tuple[str, State]]:
        """Yield the name of each node when it is done, with the state after it."""
        state: State = {}
        start: State = {"question": question}
        limits: RunnableConfig = {"recursion_limit": MAX_NODES}
        modes: list[StreamMode] = ["updates", "values"]
        for mode, chunk in self._graph.stream(start, limits, stream_mode=modes):
            if mode == "updates":
                (name,) = cast(dict[str, Any], chunk)
            else:
                state = cast(State, chunk)
                if state.get("timings"):
                    yield name, state

    def answer(self, question: str) -> State:
        """Return the final state: answer, plan, results and timings."""
        *_, (_, state) = self.stream(question)
        return state
