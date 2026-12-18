"""The nodes of the main graph. Each one does one job and returns what it adds to the state."""

import time
from collections.abc import Callable, Sequence

from analyst import verify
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
    named,
    not_covered,
    only_names,
    plan_for,
    refusal,
    tasks,
)
from analyst.store import Store
from analyst.types import Answer, Fact, StepResult

REFUSED: dict[Refusal, str] = {
    "no_question": "That is not a question I can look up.",
    "off_topic": "I cannot answer this from the reports I have.",
    "not_covered": "The reports I have do not cover {names}.",
    "no_plan": "I could not split this question into steps. Please ask it in smaller parts.",
}
ABOUT = (
    " I answer questions about the annual reports of {companies}. They give figures for {years},"
    " and management's explanations for {report_years}. You can ask, for example: What were"
    " {company}'s total assets in {last}? How did {company}'s revenue change in {last}, and why?"
)
NOT_YET = {
    "calculate": "Ratios and changes cannot be calculated yet.",
    "research": "The text of the reports cannot be searched yet.",
}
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


def references(state: State) -> dict[str, Fact]:
    """Number all figures found so far: f1, f2, ..."""
    found = [fact for result in state.get("results", {}).values() for fact in result.facts]
    return {f"f{number}": fact for number, fact in enumerate(found, start=1)}


class Nodes:
    def __init__(self, llm: LLM, store: Store) -> None:
        self._llm = llm
        self._store = store

    def plan(self, state: State) -> tuple[State, tuple[Call, ...]]:
        """Split the question into steps, or refuse it with the reason."""
        question, store = state["question"], self._store
        if only_names(question, store.companies):
            return {"refusal": "no_question", "answer": self._refusal("no_question")}, ()
        prompt = prompts.plan(question, store.companies, store.years, store.report_years)
        companies = named(question, store.companies) or store.companies
        schema = plan_for(companies, store.years, store.report_years)
        try:
            reply = self._llm.complete(prompt, schema)
        except InvalidAnswer as error:  # twice, the second time with the reason
            return {"refusal": "no_plan", "answer": self._refusal("no_plan")}, error.calls
        plan = Plan.of(reply.value, question, store.report_years[-1])
        missing = not_covered(question, plan, store.companies, store.years)
        update: State = {"plan": plan, "not_covered": missing, "attempts": 0}
        if reason := refusal(question, plan, store.companies, store.years):
            update |= {"refusal": reason, "answer": self._refusal(reason, missing)}
        else:
            update["tasks"] = tasks(plan.steps)
        return update, reply.calls

    def _refusal(self, reason: Refusal, names: Sequence[str] = ()) -> Answer:
        store = self._store
        about = ABOUT.format(
            companies=prompts.names(store.companies),
            years=prompts.names([str(year) for year in store.years]),
            report_years=prompts.names([str(year) for year in store.report_years]),
            company=store.companies[0],
            last=store.report_years[-1],
        )
        return Answer(text=REFUSED[reason].format(names=prompts.names(names)) + about, refused=True)

    def facts(self, state: State) -> tuple[State, tuple[Call, ...]]:
        """Look up the figures of the next step. No model."""
        task = open_task(state)
        assert task is not None and isinstance(task.step, FactStep)  # the routing made sure
        step, result = task.step, StepResult()
        for year in step.years:
            if fact := self._store.fact(step.company, step.item, year):
                result.facts.append(fact)
            else:
                name = step.item.replace("_", " ")
                result.missing.append(f"{step.company}, {name}, {year}")
        return {"results": {task.id: result}}, ()

    def calculate(self, state: State) -> tuple[State, tuple[Call, ...]]:
        """Work out a ratio or a change. No model. The calculation itself comes with T19."""
        task = open_task(state)
        assert task is not None and isinstance(task.step, RatioStep | ChangeStep)
        return {"results": {task.id: StepResult(error=NOT_YET["calculate"])}}, ()

    def research(self, state: State) -> tuple[State, tuple[Call, ...]]:
        """Search the text of the reports. The search itself comes with T20."""
        task = open_task(state)
        assert task is not None and isinstance(task.step, NarrativeStep)
        return {"results": {task.id: StepResult(error=NOT_YET["research"])}}, ()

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
        parts += dict.fromkeys(result.error for result in results if result.error)
        missing = state["not_covered"] + [name for result in results for name in result.missing]
        if missing:
            parts.append(f"Not in the reports I have: {'; '.join(missing)}.")
        return {"problems": problems, "answer": Answer(text=" ".join(parts), facts=used)}, ()


def cite(fact: Fact) -> str:
    return f"{fact.amount} ({fact.report}, PDF page {fact.page_pdf})"
