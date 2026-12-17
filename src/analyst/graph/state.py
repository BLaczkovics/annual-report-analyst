"""What the nodes of the main graph share."""

import operator
from dataclasses import dataclass
from typing import Annotated, TypedDict

from analyst.types import Answer, Plan, StepResult


@dataclass(frozen=True)
class Timing:
    node: str
    seconds: float
    model_seconds: float  # the part spent in the language model


def merge(old: dict[str, StepResult], new: dict[str, StepResult]) -> dict[str, StepResult]:
    return old | new


class State(TypedDict, total=False):
    question: str
    plan: Plan
    results: Annotated[dict[str, StepResult], merge]  # by step: s1, s2, ...
    draft: str
    problems: dict[str, str]  # sentences of the draft that must not be shown, with the reason
    attempts: int  # drafts written so far
    answer: Answer
    timings: Annotated[list[Timing], operator.add]
