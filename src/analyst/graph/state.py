"""What the nodes of the main graph share."""

import operator
from dataclasses import dataclass
from typing import Annotated, TypedDict

from analyst.plans import Plan, Refusal, Task
from analyst.types import Answer, StepResult


@dataclass(frozen=True)
class Timing:
    node: str
    seconds: float
    model_seconds: float  # the part spent in the language model


def merge(old: dict[str, StepResult], new: dict[str, StepResult]) -> dict[str, StepResult]:
    return old | new


class State(TypedDict, total=False):
    question: str
    plan: Plan  # as the model wrote it, tidied up; absent if it wrote none that is valid
    tasks: list[Task]  # the steps in the order they are carried out, with what they need
    refusal: Refusal  # why nothing is looked up
    not_covered: list[str]  # companies and years of the question without a report
    results: Annotated[dict[str, StepResult], merge]  # by task: s1, s2, ...
    draft: str
    problems: dict[str, str]  # sentences of the draft that must not be shown, with the reason
    attempts: int  # drafts written so far
    answer: Answer
    timings: Annotated[list[Timing], operator.add]
