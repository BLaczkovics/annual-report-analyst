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
from analyst.plans import (
    ChangeStep,
    FactStep,
    NarrativeStep,
    Plan,
    RatioStep,
    Refusal,
    Step,
    inputs,
    tidy,
)
from analyst.store import Store
from evaluation import questions

BUILDING = Path(__file__).with_name("planning.yaml")


class Case(questions.Strict):
    """One question of planning.yaml, or the part of questions.yaml that concerns the plan."""

    number: int | None = None  # in analyst_questions.md
    question: str
    plans: list[list[questions.Step]]
    more: bool = False  # further steps are right too
    # The reasons that are right if the question may be refused. To call a real question none, or
    # to find no plan for it, is a mistake.
    refused: tuple[Refusal, ...] = ("off_topic", "not_covered")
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


def joined(steps: Iterable[Step]) -> list[Step]:
    """All searches in the reports of a company as one, because their wording is free.

    A ratio counts once, also if its change is asked for beside it.
    """
    free: dict[str, dict[str, object]] = {"narrative": {"topic": ""}, "ratio": {"change": False}}
    return tidy(step.model_copy(update=free.get(step.kind)) for step in steps)


def write(steps: Iterable[Step]) -> list[str]:
    """Describe the steps as in the files."""
    found = []
    for step in joined(steps):
        name = step.model_dump().get("item") or step.model_dump().get("name")
        words = [step.kind, step.company, *filter(None, [name]), *map(str, step.years)]
        found.append(" ".join(words))
    return sorted(found)


def searches(steps: Iterable[Step]) -> int:
    """Count the searches beyond the first in the same reports. Each costs time."""
    found = [step for step in steps if isinstance(step, NarrativeStep)]
    return len(found) - len({step.company for step in found})


def contains(planned: Sequence[Step], expected: Sequence[Step]) -> bool:
    """Say whether everything expected is planned, maybe for more years or with more steps."""
    if not expected:
        return not planned
    looked_up = {figure for step in planned for figure in inputs(step)}

    def found(step: Step) -> bool:
        if isinstance(step, FactStep):  # also if a ratio looks it up
            return inputs(step) <= looked_up
        ignored = {"years", "topic", "change", "terms"}
        return any(
            step.model_dump(exclude=ignored) == other.model_dump(exclude=ignored)
            and set(step.years) <= set(other.years)
            for other in joined(planned)
        )

    return all(found(step) for step in expected)


@dataclass(frozen=True)
class Outcome:
    case: Case
    plan: Plan
    seconds: float  # in the model
    right: bool  # as expected
    complete: bool  # nothing that is needed is missing


def judge(case: Case, state: State) -> Outcome:
    """Compare the state after planning with what was expected."""
    plan = state["plan"]
    options = [[read(step) for step in option] for option in case.plans]
    complete = any(contains(plan.steps, option) for option in options)
    if plan.refusal:
        complete = complete and plan.refusal in case.refused
    if case.not_covered is not None:
        complete = complete and sorted(plan.not_covered) == sorted(case.not_covered)
    right = complete and (case.more or write(plan.steps) in [write(option) for option in options])
    return Outcome(case, plan, state["timings"][0].model_seconds, right, complete)


def run(analyst: Analyst, cases: Iterable[Case]) -> list[Outcome]:
    """Plan every question. The steps themselves are not carried out."""
    return [judge(case, next(analyst.stream(case.question))[1]) for case in cases]


def report(outcomes: Sequence[Outcome]) -> Iterator[str]:
    """The table of all plans, with the sums above it."""
    total = len(outcomes)
    seconds = sorted(outcome.seconds for outcome in outcomes)
    several = sum(searches(outcome.plan.steps) > 0 for outcome in outcomes)
    yield f"- Right, with no step too many: {sum(o.right for o in outcomes)} of {total}"
    yield f"- Nothing needed is missing: {sum(o.complete for o in outcomes)} of {total}"
    yield f"- Several searches in the reports of one company, counted as one: {several} of {total}"
    yield f"- Model time: median {seconds[total // 2]:.1f} s, longest {seconds[-1]:.1f} s"
    yield ""
    yield "| No. | Question | Planned | Result | Expected, if different |"
    yield "|---|---|---|---|---|"
    for o in outcomes:
        planned = "<br>".join(write(o.plan.steps)) or f"refused: {o.plan.refusal}"
        if extra := searches(o.plan.steps):
            planned += f"<br>(and {extra} more search{'es' if extra > 1 else ''})"
        planned += named(o.plan.not_covered)
        result = "right" if o.right else "extra steps" if o.complete else "**wrong**"
        expected = ""
        if not o.right:
            refused = f"refused: {' or '.join(o.case.refused)}"
            expected = "<br>or ".join(", ".join(plan) or refused for plan in o.case.plans)
            expected += named(o.case.not_covered or [])
        yield f"| {o.case.number or ''} | {o.case.question} | {planned} | {result} | {expected} |"


def named(not_covered: Sequence[str]) -> str:
    return f"<br>not covered: {', '.join(not_covered)}" if not_covered else ""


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
