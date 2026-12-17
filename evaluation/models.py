"""Compare language models on planning and on writing with references (MD-1).

python -m evaluation.models qwen3:8b granite4.2:8b ministral-3:8b

The cases and the rule for choosing are in model_test.yaml. All models get the same prompts.
"""

import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, Field

from analyst.config import Settings
from analyst.llm import LLM, Call, InvalidAnswer

CASES = Path(__file__).with_name("model_test.yaml")
RUNS = 3

Line = Literal[
    "revenue", "operating_profit", "profit_before_tax", "net_profit", "staff_costs",
    "depreciation", "total_assets", "non_current_assets", "current_assets", "inventories", "cash",
    "equity", "total_liabilities", "non_current_liabilities", "current_liabilities",
    "long_term_debt", "short_term_debt", "operating_cash_flow", "investing_cash_flow",
    "financing_cash_flow",
]  # fmt: skip
Ratio = Literal[
    "operating_margin", "net_margin", "current_ratio", "liabilities_to_equity",
    "return_on_equity", "cash_flow_to_profit", "revenue_growth", "operating_profit_growth",
    "net_profit_growth",
]  # fmt: skip
Company = Literal["MOL", "MVM"]
Years = list[Literal[2023, 2024, 2025]]


class FactStep(BaseModel):
    kind: Literal["fact"]
    company: Company
    item: Line
    years: Years = Field(min_length=1, max_length=3)


class RatioStep(BaseModel):
    kind: Literal["ratio"]
    company: Company
    name: Ratio
    years: Years = Field(min_length=1, max_length=3)


class NarrativeStep(BaseModel):
    kind: Literal["narrative"]
    company: Company
    topic: str
    years: Years = Field(min_length=1, max_length=2)


class Plan(BaseModel):
    """The plan as T18 will need it: all three kinds of step."""

    answerable: bool
    steps: list[FactStep | RatioStep | NarrativeStep] = Field(max_length=6)


PLANNING = """\
You plan how to answer a question about the annual reports of MOL and MVM.
There are three kinds of step:
- fact: look up a line of the financial statements, for 2023, 2024 or 2025.
- ratio: calculate a ratio or a growth rate. Its inputs are looked up automatically.
- narrative: search what management writes in the reports for 2024 or 2025, such as reasons.

Use one step for each company and each line, ratio or topic, with all the years it needs. Plan \
only what the question asks for. If it names no year, use 2025. If the reports of MOL and MVM \
cannot answer it, set "answerable" to false and leave "steps" empty.

Question: {question}"""

WRITING = """\
Answer the question in at most three sentences. Use only these results:
{results}

[f..] are figures and [r..] are ratios. You do not see their values. Write the reference where the \
value belongs, as if the value stood there, for example: "Inventories of ABC were [f1] in 2020." \
[c..] are passages from the report. Put the reference at the end of each sentence that uses one. \
Never type a number yourself, except a year. Say what was not found.

Question: {question}"""

_REFERENCE = re.compile(r"\[([frc]\d+)\]")


@dataclass
class Outcome:
    question: str
    passed: bool
    answer: str
    reason: str = ""
    calls: tuple[Call, ...] = ()
    complete: bool = False  # everything needed is planned, maybe with extra steps


@dataclass
class Score:
    model: str
    planning: list[Outcome] = field(default_factory=list)
    writing: list[Outcome] = field(default_factory=list)

    @property
    def calls(self) -> list[Call]:
        return [call for outcome in self.planning + self.writing for call in outcome.calls]


def steps_of(plan: Plan) -> list[str]:
    """Describe a plan as in model_test.yaml. The wording of a search topic is free."""
    if not plan.answerable:
        return []
    found = []
    for step in plan.steps:
        name = {"fact": "item", "ratio": "name"}.get(step.kind)
        parts = [step.kind, step.company, *([getattr(step, name)] if name else [])]
        found.append(" ".join([*parts, *map(str, sorted(step.years))]))
    return sorted(found)


def check_plan(plan: Plan, accept: list[list[str]]) -> str:
    """Return what is wrong, or an empty string."""
    if plan.answerable and not plan.steps:
        return "answerable, but without steps"
    steps = steps_of(plan)
    return "" if steps in [sorted(option) for option in accept] else f"planned {steps}"


def has_all(plan: Plan, accept: list[list[str]]) -> bool:
    """Say whether the plan holds everything one of the options needs, maybe with extra steps.

    For information only: extra steps cost time, missing ones make the answer wrong.
    """
    planned = [set(step.split()) for step in steps_of(plan)]
    for option in accept:
        if option and all(any(set(s.split()) <= p for p in planned) for s in option):
            return True
        if not option and not planned:
            return True
    return False


def check_text(text: str, case: dict[str, Any]) -> str:
    """Return what is wrong, or an empty string."""
    results = "\n".join(case["results"])
    known, used = set(_REFERENCE.findall(results)), set(_REFERENCE.findall(text))
    if unknown := used - known:
        return f"reference does not exist: {sorted(unknown)}"
    if unused := set(case["must_use"]) - used:
        return f"not used: {sorted(unused)}"
    # Only the words of a passage count, not its year and page: "[c1] Alfa, 2025, p. 9: ..."
    passages = " ".join(r.split(": ", 1)[1] for r in case["results"] if r.startswith("[c"))
    for number in re.findall(r"\d[\d.,]*", re.sub(r"\b20\d\d\b", "", _REFERENCE.sub("", text))):
        if number.rstrip(".,") not in re.findall(r"\d+", passages):
            return f"typed a number: {number}"
    if "must_say" in case and not re.search(case["must_say"], text, flags=re.IGNORECASE):
        return "does not answer the question"
    return ""


def run(llm: LLM, cases: dict[str, Any], runs: int = RUNS) -> Score:
    score = Score(llm.settings.model)
    for _ in range(runs):
        for case in cases["planning"]:
            try:
                reply = llm.complete(PLANNING.format(question=case["question"]), Plan)
            except InvalidAnswer as error:
                score.planning.append(Outcome(case["question"], False, "", str(error)))
                continue
            wrong = check_plan(reply.value, case["accept"])
            text = ", ".join(steps_of(reply.value)) or "refused"
            complete = has_all(reply.value, case["accept"])
            score.planning.append(
                Outcome(case["question"], not wrong, text, wrong, reply.calls, complete)
            )
        for case in cases["writing"]:
            results = "\n".join(case["results"])
            prompt = WRITING.format(results=results, question=case["question"])
            try:
                written = llm.complete(prompt)
            except InvalidAnswer as error:
                score.writing.append(Outcome(case["question"], False, "", str(error)))
                continue
            wrong = check_text(written.value, case)
            outcome = Outcome(case["question"], not wrong, written.value, wrong, written.calls)
            score.writing.append(outcome)
    return score


def report(score: Score, gpu: str) -> str:
    """One line of the table."""
    planned, written, calls = score.planning, score.writing, score.calls
    first_try = sum(len(outcome.calls) == 1 for outcome in planned)
    seconds = sorted(call.model_seconds for call in calls)
    writing_time = sum(call.model_seconds for call in calls)
    tokens = sum(call.output_tokens for call in calls)
    return (
        f"| {score.model} | {sum(o.passed for o in planned)} of {len(planned)}"
        f" | {sum(o.complete for o in planned)} of {len(planned)}"
        f" | {first_try} of {len(planned)} | {sum(o.passed for o in written)} of {len(written)}"
        f" | {seconds[len(seconds) // 2]:.1f} s | {tokens / writing_time:.0f} | {gpu} |"
    )


def main() -> int:
    cases = yaml.safe_load(CASES.read_text(encoding="utf-8"))
    table = [
        "| Model | Right plans | Nothing needed is missing | Valid JSON at once | Right texts"
        " | Median time per call | Tokens per second, reading included | On the GPU with bge-m3 |",
        "|---|---|---|---|---|---|---|---|",
    ]
    details = []
    for model in sys.argv[1:]:
        llm = LLM(Settings.from_env().model_copy(update={"model": model}))
        gpu = "recorded"
        if llm.settings.mode != "replay":
            llm.load()
            states = llm.states()
            gpu = ", ".join(f"{state.gpu_share or 0:.0%}" for state in states)
        score = run(llm, cases)
        table.append(report(score, gpu))
        details.append(f"\n## {model}\n")
        for outcome in score.planning + score.writing:
            mark = "ok  " if outcome.passed else "FAIL"
            details.append(f"{mark} {outcome.question}\n       {outcome.answer}")
            if outcome.reason:
                details.append(f"       -> {outcome.reason}")
    print("\n".join(table + details))
    return 0


if __name__ == "__main__":
    sys.exit(main())
