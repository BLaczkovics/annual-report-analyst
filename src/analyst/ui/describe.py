"""Says in one line what a node has just done, for the page and for traces."""

from analyst.graph.state import State
from analyst.plans import ChangeStep, FactStep, NarrativeStep, RatioStep, Step
from analyst.types import SearchResult, Writing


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
        case NarrativeStep():
            what = f'search for "{step.topic}"'
    return f"{step.company}, {what.replace('_', ' ')}, {years}"


def _search(search: SearchResult) -> str:
    passes = [", ".join(f'"{query}"' for query in queries) for queries in search.queries]
    kept = len(search.found)
    line = f"searched {', then '.join(passes)}; kept {kept} of {len(search.passages)} passages"
    pages = [f"{year}, PDF page {numbers}" for year, numbers in search.pages().items()]
    line += f": {'; '.join(pages)}" if pages else ""
    return line + (f"; stopped: {search.failed}" if search.failed else "")


def _writing(draft: Writing) -> str:
    parts = []
    if choice := draft.choice:
        answer = "" if choice.reply == "neither" else f"{choice.reply}, "
        parts.append(f"chose {answer}{' '.join(choice.statements) or 'the figures alone'}")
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
        result = list(state["results"].values())[-1]
        found = [f"{figure.label} {figure.year}: {figure.amount}" for figure in result.figures]
        if result.search:
            found.append(_search(result.search))
            return "; ".join(found)
        found += [f"not found: {name}" for name in result.missing]
        return "; ".join(found + result.errors)
    if node == "synthesise":
        return _writing(state["draft"])
    if state["problems"]:
        return "; ".join(f'rejected "{s}": {reason}' for s, reason in state["problems"].items())
    return "every quote is in its passage" if state["draft"].readings else "nothing to check"


def cell(text: str) -> str:
    """A bar in a label would shift all figures of a table by one column."""
    return text.replace("|", "\\|")
