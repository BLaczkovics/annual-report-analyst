"""Says in one line what a node has just done, for the page and for traces."""

from collections import Counter
from collections.abc import Sequence

from analyst.graph.state import State
from analyst.plans import (
    CalculationStep,
    ChangeStep,
    FactStep,
    NarrativeStep,
    RatioStep,
    Step,
    in_words,
)
from analyst.rag.graph import SearchState
from analyst.types import SearchResult, SumCheck, Writing


def _step(step: Step) -> str:
    years = ", ".join(map(str, step.years))
    what: str
    match step:
        case FactStep():
            what = step.item
        case RatioStep():
            what = f"change of {step.name}" if step.change else step.name
        case ChangeStep():
            what = f"change of {step.item}"
        case CalculationStep():
            what = in_words(step.terms)
        case NarrativeStep():
            what = f'search for "{step.topic}"'
    return f"{step.company}, {what.replace('_', ' ')}, {years}"


def _quoted(queries: Sequence[str]) -> str:
    return ", ".join(f'"{query}"' for query in queries)


def _search(search: SearchResult) -> str:
    passes = [_quoted(queries) for queries in search.queries]
    kept = len(search.found)
    line = f"searched {', then '.join(passes)}; kept {kept} of {len(search.passages)} passages"
    pages = [f"{year}, PDF page {numbers}" for year, numbers in search.pages().items()]
    line += f": {'; '.join(pages)}" if pages else ""
    return line + (f"; stopped: {search.failed}" if search.failed else "")


def _writing(draft: Writing) -> str:
    parts = []
    if choice := draft.choice:
        parts.append(f"chose {' '.join(choice.statements) or 'the figures alone'}")
        if choice.other:
            parts.append(f"not exactly asked for: {', '.join(choice.other)}")
    for reading in draft.readings.values():
        parts.append(f"the passages state it: {reading.stated}; {len(reading.findings)} quotes")
    if draft.failed:
        parts.append(f"the model could not be used: {draft.failed}")
    return "; ".join(parts) or "nothing to write"


def describe(node: str, state: State) -> str:
    """Say in one line what a node has just done."""
    if node == "plan":
        if "answer" in state:
            return f"refused: {state['plan'].refusal}".replace("_", " ")
        return "; ".join(_step(step) for step in state["plan"].steps)
    if node in ("facts", "calculate", "research"):
        task, result = list(state["results"].items())[-1]
        asked = next(_step(one.step) for one in state["tasks"] if one.id == task)
        if result.search:
            return f"{asked} → {_search(result.search)}"
        found = [f"{figure.label} {figure.year}: {figure.amount}" for figure in result.figures]
        found += [f"not found: {name}" for name in result.missing]
        return f"{asked} → {'; '.join(found + result.errors)}"
    if node == "synthesise":
        return _writing(state["draft"])
    if state["problems"]:
        return "; ".join(f'rejected "{s}": {reason}' for s, reason in state["problems"].items())
    checked = any(reading.stated != "no" for reading in state["draft"].readings.values())
    return "every quote is in its passage" if checked else "nothing to check"


def describe_search(node: str, state: SearchState) -> str:
    """The same for the steps inside a search."""
    if failed := state.get("failed"):
        return f"stopped: {failed}"
    if node == "rewrite":
        return (
            f"search for {_quoted(state['queries'][-1])}"
            if state["queries"][-1]
            else "no new words"
        )
    if node == "retrieve":
        found = {passage.id for _, passages in state["candidates"] for passage in passages}
        return f"{len(found)} passages are close in meaning"
    if node == "rerank":
        scores = [passage.rerank_score or 0 for passage in state["chosen"]]
        if not scores:
            return "nothing to read"
        return (
            f"kept the {len(scores)} that fit best, scores {max(scores):.2f} to {min(scores):.2f}"
        )
    judged = state.get("passages", [])[-len(state["chosen"]) :] if state["chosen"] else []
    counts = Counter(passage.grade for passage in judged)
    return "; ".join(f"{grade}: {number}" for grade, number in counts.items()) or "nothing to judge"


def after_failure(state: State) -> tuple[str, bool]:
    """Say what is shown although the model failed while writing, and whether text is missing."""
    results, draft = state["results"], state["draft"]
    unread = any(
        result.search and result.search.found and not result.search.failed
        for task, result in results.items()
        if task not in draft.readings
    )
    figures = " The figures are not affected: they do not come from the model."
    has_figures = bool(state["answer"].figures)
    if unread:
        shown = "Instead of what the reports say about this, you see only the pages that may help."
        if draft.readings:  # the other search was read
            shown = "For a part of the question you see only the pages that may help."
        text = f"The model failed while it wrote the answer. {shown} You can ask again."
        return text + figures * has_figures, True
    if has_figures and not draft.choice:
        text = (
            "The model failed while it wrote the answer, so a sentence that sums the figures up may"
            " be missing."
        )
        return text + figures, False
    if not draft.failed:  # the second draft has what the first one lacked
        return "", False
    text = (
        "The model failed while it corrected the answer. What had not passed the checks is left"
        " out, or shown in the words of the report."
    )
    return text + figures * has_figures, False


def check_line(check: SumCheck) -> str:
    """A company can print two values for one line. That is no wrong sum."""
    if check.passed:
        return f"- right: {check.rule}"
    if check.between_statements:
        return f"- the report prints another value in another statement: {check.rule}"
    return f"- **wrong**: {check.rule}"
