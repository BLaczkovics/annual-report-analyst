"""The nodes of the main graph. Each one does one job and returns what it adds to the state."""

import time
from collections.abc import Callable, Iterator, Sequence

from analyst import verify
from analyst.cite import add, cite, notes
from analyst.cite import inputs as sources
from analyst.graph import prompts
from analyst.graph.routing import MAX_DRAFTS, open_task
from analyst.graph.state import State, Timing
from analyst.llm import LLM, Call, InvalidAnswer
from analyst.plans import (
    ChangeStep,
    FactStep,
    NarrativeStep,
    Plan,
    RatioStep,
    Refusal,
    inputs,
    plan_for,
    tasks,
)
from analyst.question import asks_for_nothing, companies
from analyst.rag.graph import Searcher
from analyst.settle import Reports, settle
from analyst.store import Store
from analyst.tools import compute_ratio, explain_change, lookup_fact, search_reports
from analyst.types import Answer, Fact, Figure, Item, StepResult

REFUSED: dict[Refusal, str] = {
    "no_question": "That is not a question I can look up.",
    "off_topic": "I cannot answer this from the reports I have.",
    "not_covered": "The reports I have do not cover {names}.",
    "no_company": "Please name the company. I have reports of {companies}.",
    "no_plan": "I could not split this question into steps. Please ask it in smaller parts.",
}
ABOUT = (
    " I answer questions about the annual reports of {companies}. They give figures for {years},"
    " and management's explanations for {report_years}. You can ask, for example: What were"
    " {company}'s total assets in {last}? How did {company}'s revenue change in {last}, and why?"
)
FULL = "Your question may ask for more than I looked up. Please ask for the rest separately."
REMOVED = "Part of the answer was left out, because it could not be supported by the reports."


def timed(node: Callable[[State], tuple[State, tuple[Call, ...]]]) -> Callable[[State], State]:
    """Add the duration of a node, and the part of it spent in the model, to the state."""

    def run(state: State) -> State:
        started = time.perf_counter()
        update, calls = node(state)
        seconds = time.perf_counter() - started
        model_seconds = sum(call.model_seconds for call in calls)
        return {**update, "timings": [Timing(node.__name__, seconds, model_seconds)]}

    return run


Key = tuple[str, Item | None, int]


def _key(fact: Fact) -> Key:
    return fact.company, fact.item, fact.year


def _wanted(state: State) -> set[Key]:
    """The figures the question asks for, not only as an input of a ratio or a change."""
    changed = {
        _key(fact)
        for result in state.get("results", {}).values()
        for change in result.changes
        for fact in (change.old, change.new)
        if isinstance(fact, Fact)
    }
    wanted: set[Key] = set()
    for step in state["plan"].steps:
        if isinstance(step, FactStep):
            wanted |= inputs(step)
        elif isinstance(step, ChangeStep):  # if it has no result, the figure stands for itself
            wanted |= inputs(step) - changed
    return wanted


def asked(state: State) -> Iterator[tuple[StepResult, list[Figure]]]:
    """The results with the figures the answer is written about.

    Inputs that nobody asked for are left out: a model that sees them writes about them instead,
    or takes one for the ratio.
    """
    wanted = _wanted(state)
    for result in state.get("results", {}).values():
        figures = [f for f in result.figures if not isinstance(f, Fact) or _key(f) in wanted]
        if figures or not result.facts:
            yield result, figures


def references(state: State) -> dict[str, Figure]:
    """Number what the answer can refer to: f1, f2, ..."""
    found = [figure for _, figures in asked(state) for figure in figures]
    return {f"f{number}": figure for number, figure in enumerate(found, start=1)}


def left_over(state: State) -> list[Fact]:
    """Inputs of a calculation that has no result. Code adds them under their own name."""
    results = state["results"].values()
    calculated = [f for r in results for f in r.figures if not isinstance(f, Fact)]
    shown = _wanted(state) | {_key(fact) for figure in calculated for fact in sources(figure)}
    return [fact for result in results for fact in result.facts if _key(fact) not in shown]


class Nodes:
    def __init__(self, llm: LLM, store: Store, searcher: Searcher) -> None:
        self._llm = llm
        self._store = store
        self._searcher = searcher

    def plan(self, state: State) -> tuple[State, tuple[Call, ...]]:
        """Split the question into steps, or refuse it with the reason."""
        question, store = state["question"], self._store
        calls: tuple[Call, ...] = ()
        if asks_for_nothing(question, store.companies):
            plan = Plan(refusal="no_question")
        else:
            prompt = prompts.plan(question, store.companies, store.years, store.report_years)
            allowed = companies(question, store.companies) or store.companies
            schema = plan_for(allowed, store.years, store.report_years)
            try:
                reply = self._llm.complete(prompt, schema)
                plan = settle(question, reply.value, Reports(store.years, store.reports))
                calls = reply.calls
            except InvalidAnswer as error:  # twice, the second time with the reason
                plan, calls = Plan(refusal="no_plan"), error.calls
        update: State = {"plan": plan, "tasks": tasks(plan.steps), "attempts": 0}
        if plan.refusal:
            update["answer"] = self._refuse(plan.refusal, plan.not_covered)
        return update, calls

    def _refuse(self, reason: Refusal, not_covered: Sequence[str]) -> Answer:
        store = self._store
        own = prompts.names(store.companies)
        text = REFUSED[reason].format(names=prompts.names(not_covered), companies=own)
        about = ABOUT.format(
            companies=own,
            years=prompts.names([str(year) for year in store.years]),
            report_years=prompts.names([str(year) for year in store.report_years]),
            company=store.companies[0],
            last=store.report_years[-1],
        )
        return Answer(text=text + about, refused=True)

    def facts(self, state: State) -> tuple[State, tuple[Call, ...]]:
        """Look up the figures of the next step. No model."""
        task = open_task(state)
        assert task is not None and isinstance(task.step, FactStep)  # the routing made sure
        step = task.step
        result = lookup_fact(self._store, step.company, step.item, step.years)
        return {"results": {task.id: result}}, ()

    def calculate(self, state: State) -> tuple[State, tuple[Call, ...]]:
        """Work out a ratio or a change. No model."""
        task = open_task(state)
        assert task is not None and isinstance(task.step, RatioStep | ChangeStep)
        step = task.step
        if isinstance(step, ChangeStep):
            result = explain_change(self._store, step.company, step.item, step.years)
        else:
            calculate = explain_change if step.change else compute_ratio
            result = calculate(self._store, step.company, step.name, step.years)
        return {"results": {task.id: result}}, ()

    def research(self, state: State) -> tuple[State, tuple[Call, ...]]:
        """Search the text of the reports. The module for it has a graph of its own."""
        task = open_task(state)
        assert task is not None and isinstance(task.step, NarrativeStep)
        # If the question also asks for a figure, a page about the figure would count as an answer.
        only_text = all(isinstance(step, NarrativeStep) for step in state["plan"].steps)
        question = state["question"] if only_text else ""
        result, calls = search_reports(self._searcher, question, task.step)
        return {"results": {task.id: result}}, calls

    def synthesise(self, state: State) -> tuple[State, tuple[Call, ...]]:
        """Write a draft with references in place of figures."""
        facts = references(state)
        if not facts:  # nothing to write about; `verify` says what is missing
            return {"draft": "", "attempts": state["attempts"] + 1}, ()
        reply = self._llm.complete(
            prompts.synthesise(state["question"], facts, state.get("problems", {}))
        )
        return {"draft": reply.value, "attempts": state["attempts"] + 1}, reply.calls

    def verify(self, state: State) -> tuple[State, tuple[Call, ...]]:
        """Check the draft, then put the figures in. No model."""
        facts, draft = references(state), state["draft"]
        problems = verify.problems(draft, facts)
        if problems and state["attempts"] < MAX_DRAFTS:
            return {"problems": problems}, ()

        kept = [] if draft in problems else verify.sentences(draft)
        kept = [sentence for sentence in kept if sentence not in problems]
        used = [facts[r] for r in dict.fromkeys(verify.REFERENCE.findall(" ".join(kept)))]
        parts = [verify.REFERENCE.sub(lambda m: cite(facts[m[1]]), s) for s in kept]
        if problems:
            parts.append(REMOVED)
        results = state["results"].values()
        left_out = [figure for figure in facts.values() if figure not in used]
        left_out += left_over(state)
        parts += [add(figure) for figure in left_out]
        parts += dict.fromkeys(notes([*used, *left_out]))
        parts += dict.fromkeys(note for result, _ in asked(state) for note in result.notes)
        parts += dict.fromkeys(error for result in results for error in result.errors)
        missing = state["plan"].not_covered + [
            name for result in results for name in result.missing
        ]
        if missing:
            parts.append(f"Not in the reports I have: {'; '.join(missing)}.")
        if state["plan"].full:
            parts.append(FULL)
        return {
            "problems": problems,
            "answer": Answer(text=" ".join(parts), figures=[*used, *left_out]),
        }, ()
