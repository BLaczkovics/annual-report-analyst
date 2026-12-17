"""Decides which node comes next. The decision depends on the state only."""

from langgraph.graph import END

from analyst.graph.state import State

NODE_FOR = {"fact": "facts"}  # kind of step -> node
MAX_DRAFTS = 2


def first_open_step(state: State) -> int | None:
    """Return the position of the first planned step that has no result yet."""
    results = state.get("results", {})
    for position in range(len(state["plan"].steps)):
        if step_id(position) not in results:
            return position
    return None


def step_id(position: int) -> str:
    return f"s{position + 1}"


def next_node(state: State) -> str:
    """After `plan` and after every step."""
    if state["plan"].out_of_scope:
        return END
    position = first_open_step(state)
    if position is None:
        return "synthesise"
    return NODE_FOR[state["plan"].steps[position].kind]


def after_verify(state: State) -> str:
    """Write the draft again once if a sentence was rejected. Otherwise the answer is ready."""
    return END if "answer" in state else "synthesise"
