"""Compare the plans of the system with the expected ones.

python -m evaluation.plans building        the questions used while writing the prompt
python -m evaluation.plans evaluation      the 20 questions, which were not used for it

A plan is right if it equals one of the expected plans. The wording of a search is free, and
double work that the app drops anyway is not counted. Extra steps cost time, missing ones make the
answer wrong, so both are counted separately.
"""

import sys
from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass
from pathlib import Path

import yaml

from analyst.config import Settings
from analyst.graph.build import Analyst
from analyst.graph.state import State
from analyst.llm import LLM
from analyst.plans import ChangeStep, FactStep, NarrativeStep, RatioStep, Refusal, Step, tidy
from analyst.store import Store
from evaluation import questions

BUILDING = Path(__file__).with_name("planning.yaml")


class Case(questions.Strict):
    """One question of planning.yaml, or the part of questions.yaml that concerns the plan."""

    number: int | None = None  # in analyst_questions.md
    question: str
    plans: list[list[questions.Step]]
    more: bool = False  # further steps are right too
    refused: Refusal | None = None  # the reason, if only one is right
    not_covered: list[str] | None = None  # what the answer has to name as missing


def building() -> list[Case]:
    data = yaml.safe_load(BUILDING.read_text(encoding="utf-8"))
    return [Case.model_validate(entry) for entry in data["questions"]]


def evaluation() -> list[Case]:
    return [
        Case(number=entry.number, question=entry.question, plans=entry.plans)
        for entry in questions.load()
    ]


def read(text: str) -> Step:
    """Turn "ratio MOL net_debt 2024 2025" into a step."""
    kind, company, *rest = text.split()
    years = [int(word) for word in rest if word.isdigit()]
    name = "" if kind == "narrative" else rest[0]
    values = {"company": company, "years": years}
    match kind:
        case "fact":
            return FactStep.model_validate(values | {"item": name})
        case "ratio":
            return RatioStep.model_validate(values | {"name": name})
        case "change":
            return ChangeStep.model_validate(values | {"item": name})
    return NarrativeStep.model_validate(values | {"topic": ""})


def write(steps: Iterable[Step]) -> list[str]:
    """Describe the steps as in the files. All searches in the same reports count as one."""
    free = [s.model_copy(update={"topic": ""}) if s.kind == "narrative" else s for s in steps]
    found = []
    for step in tidy(free):
        name = step.model_dump().get("item") or step.model_dump().get("name")
        found.append(" ".join([step.kind, step.company, *filter(None, [name])]))
        found[-1] += "".join(f" {year}" for year in step.years)
    return sorted(found)


def contains(planned: Sequence[str], expected: Sequence[str]) -> bool:
    """Say whether everything expected is planned, maybe for more years or with more steps."""
    if not expected:
        return not planned
    words = [set(step.split()) for step in planned]
    return all(any(set(step.split()) <= step_words for step_words in words) for step in expected)


@dataclass(frozen=True)
class Outcome:
    case: Case
    planned: list[str]
    reason: str | None  # of a refusal
    not_covered: list[str]
    seconds: float
    right: bool  # as expected, step for step
    complete: bool  # nothing that is needed is missing


def judge(case: Case, state: State) -> Outcome:
    """Compare the state after planning with what was expected."""
    plan = state.get("plan")
    refused = "answer" in state
    planned = [] if refused or plan is None else write(plan.steps)
    reason = state["refusal"] if refused else None
    options = [write(read(step) for step in option) for option in case.plans]
    named = state.get("not_covered", [])
    complete = any(contains(planned, option) for option in options)
    if case.refused is not None:
        complete = complete and reason == case.refused
    if case.not_covered is not None:
        complete = complete and sorted(named) == sorted(case.not_covered)
    right = complete and (planned in options or case.more)
    seconds = state["timings"][0].seconds
    return Outcome(case, planned, reason, named, seconds, right, complete)


def run(analyst: Analyst, cases: Iterable[Case]) -> list[Outcome]:
    """Plan every question. The steps themselves are not carried out."""
    return [judge(case, next(analyst.stream(case.question))[1]) for case in cases]


def report(outcomes: Sequence[Outcome]) -> Iterator[str]:
    """The table of all plans, with the sums above it."""
    total = len(outcomes)
    seconds = sorted(outcome.seconds for outcome in outcomes)
    yield f"- Right, step for step: {sum(o.right for o in outcomes)} of {total}"
    yield f"- Nothing needed is missing: {sum(o.complete for o in outcomes)} of {total}"
    yield f"- Time for a plan: median {seconds[total // 2]:.1f} s, longest {seconds[-1]:.1f} s"
    yield ""
    yield "| No. | Question | Planned | Result | Expected, if different |"
    yield "|---|---|---|---|---|"
    for o in outcomes:
        planned = "<br>".join(o.planned) or f"refused: {o.reason}"
        if o.not_covered:
            planned += f"<br>not covered: {', '.join(o.not_covered)}"
        result = "right" if o.right else "extra steps" if o.complete else "**wrong**"
        expected = (
            "" if o.right else "<br>or ".join(", ".join(p) or "refused" for p in o.case.plans)
        )
        if not o.right and o.case.refused:
            expected += f": {o.case.refused}"
        number = o.case.number or ""
        yield f"| {number} | {o.case.question} | {planned} | {result} | {expected} |"


def main() -> int:
    cases = {"building": building, "evaluation": evaluation}[sys.argv[1]]()
    settings = Settings.from_env()
    llm = LLM(settings)
    if settings.mode != "replay":
        llm.load()
    print("\n".join(report(run(Analyst(llm, Store(settings.database)), cases))))
    return 0


if __name__ == "__main__":
    sys.exit(main())
