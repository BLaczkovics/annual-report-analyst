"""Puts the nodes together."""

from collections.abc import Iterator
from typing import Any, cast

from langgraph.graph import START, StateGraph

from analyst.graph.nodes import Nodes, timed
from analyst.graph.routing import after_verify, next_node
from analyst.graph.state import State
from analyst.llm import LLM
from analyst.store import Store


class Analyst:
    """Answers questions. The page, the evaluation and the load test all use this class."""

    def __init__(self, llm: LLM, store: Store) -> None:
        nodes = Nodes(llm, store)
        graph = StateGraph(State)
        for node in (nodes.plan, nodes.facts, nodes.synthesise, nodes.verify):
            graph.add_node(node.__name__, cast(Any, timed(node)))
        graph.add_edge(START, "plan")
        graph.add_conditional_edges("plan", next_node)
        graph.add_conditional_edges("facts", next_node)
        graph.add_edge("synthesise", "verify")
        graph.add_conditional_edges("verify", after_verify)
        self._graph = graph.compile()

    def stream(self, question: str) -> Iterator[tuple[str, State]]:
        """Yield the name of each node when it is done, with the state after it."""
        state: State = {}
        start: State = {"question": question}
        for mode, chunk in self._graph.stream(start, stream_mode=["updates", "values"]):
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
