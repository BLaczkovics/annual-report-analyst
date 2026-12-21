"""Decides which node comes next. The decision depends on the state only."""

from langgraph.graph import END

from analyst.graph.state import State
from analyst.plans import Task

NODE_FOR = {
    "fact": "facts",
    "ratio": "calculate",
    "change": "calculate",
    "calculation": "calculate",
    "narrative": "research",
}  # kind of step -> node
MAX_DRAFTS = 2


def open_task(state: State) -> Task | None:
    """Return the first task without a result whose own needs have one."""
    results = state.get("results", {})
    for task in state["tasks"]:
        if task.id not in results and all(need in results for need in task.needs):
            return task
    return None


def next_node(state: State) -> str:
    """After `plan` and after every step."""
    if "answer" in state:  # refused
        return END
    task = open_task(state)
    return NODE_FOR[task.step.kind] if task else "synthesise"


def after_verify(state: State) -> str:
    """Write the draft again once if a sentence was rejected. Otherwise the answer is ready."""
    return END if "answer" in state else "synthesise"
