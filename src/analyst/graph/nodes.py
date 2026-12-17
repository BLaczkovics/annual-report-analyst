"""The nodes of the main graph. Each one does one job and returns what it adds to the state."""

import time
from collections.abc import Callable

from analyst import verify
from analyst.graph import prompts
from analyst.graph.routing import MAX_DRAFTS, first_open_step, step_id
from analyst.graph.state import State, Timing
from analyst.llm import LLM, Call
from analyst.store import Store
from analyst.types import Answer, Fact, Plan, StepResult, plan_for

REFUSAL = (
    "I cannot answer this from the reports I have. I look up lines of the balance sheet of"
    " {companies} for the years {first} to {last}, such as total assets, equity or cash."
)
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
        """Split the question into steps, or refuse it."""
        companies, years = self._store.companies, self._store.years
        prompt = prompts.plan(state["question"], companies, years)
        reply = self._llm.complete(prompt, plan_for(companies, years))
        found = Plan.model_validate(reply.value.model_dump())
        update: State = {"plan": found, "attempts": 0}
        if found.out_of_scope:
            text = REFUSAL.format(
                companies=prompts.names(companies), first=years[0], last=years[-1]
            )
            update["answer"] = Answer(text=text, refused=True)
        return update, reply.calls

    def facts(self, state: State) -> tuple[State, tuple[Call, ...]]:
        """Look up the figures of the next step. No model."""
        position = first_open_step(state)
        assert position is not None  # the routing only comes here for an open step
        step = state["plan"].steps[position]
        result = StepResult()
        for year in step.years:
            if fact := self._store.fact(step.company, step.item, year):
                result.facts.append(fact)
            else:
                name = step.item.replace("_", " ")
                result.missing.append(f"{step.company}, {name}, {year}")
        return {"results": {step_id(position): result}}, ()

    def synthesise(self, state: State) -> tuple[State, tuple[Call, ...]]:
        """Write a draft with references in place of figures."""
        facts = references(state)
        if not facts:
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
        missing = [name for result in state["results"].values() for name in result.missing]
        if missing:
            parts.append(f"Not in the reports I have: {'; '.join(missing)}.")
        return {"problems": problems, "answer": Answer(text=" ".join(parts), facts=used)}, ()


def cite(fact: Fact) -> str:
    return f"{fact.amount} ({fact.report}, PDF page {fact.page_pdf})"
