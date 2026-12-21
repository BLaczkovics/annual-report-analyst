"""Check the calculations the user describes: does the model pick the right lines?

python -m evaluation.sums first       the set after which rules were added
python -m evaluation.sums second      the set that was new to the finished rules

Searching and writing are left out. Every answer is one of these: the result is right, only its
parts are given, the text is searched, or a result is given and it is wrong.
"""

import re
import sys
from collections import Counter
from collections.abc import Iterator, Mapping, Sequence
from decimal import Decimal
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel

from analyst.config import Settings
from analyst.graph.nodes import Nodes
from analyst.graph.routing import open_task
from analyst.graph.state import State
from analyst.llm import LLM
from analyst.plans import NarrativeStep
from analyst.rag.graph import Searcher
from analyst.rag.rerank import Reranker
from analyst.store import Store
from analyst.types import Calculation, Change, Fact, Figure

SUMS = Path(__file__).parent / "sums.yaml"
MILLION = 10**6
Outcome = Literal["right", "only the parts", "searched", "wrong", "nothing calculated"]


class Part(BaseModel):
    role: Literal["plus", "minus", "divided_by"]
    company: str
    label: str
    year: int
    printed: str


class Case(BaseModel):
    number: int
    question: str
    parts: list[Part]
    result: str = ""  # empty if a part is no line of the statements
    unit: str = ""
    note: str = ""


def cases(name: str = "second") -> list[Case]:
    text = SUMS.read_text(encoding="utf-8")
    return [Case.model_validate(case) for case in yaml.safe_load(text)[name]]


def number(printed: str) -> Decimal:
    """The amount without its sign. A payment is printed as (100) or as -100."""
    return Decimal(re.sub(r"[^\d.]", "", printed))


def recalculated(case: Case) -> Decimal:
    """The result from the printed parts."""
    total = {
        role: sum((number(p.printed) for p in case.parts if p.role == role), Decimal(0))
        for role in ("plus", "minus", "divided_by")
    }
    top = total["plus"] - total["minus"]
    return top / total["divided_by"] if total["divided_by"] else top


def judge(case: Case, figures: Sequence[Figure]) -> Outcome:
    results = [figure for figure in figures if isinstance(figure, Calculation | Change)]
    if not case.result:
        return "wrong" if results else "nothing calculated"
    wanted = number(case.result)
    is_money = "million" in case.unit

    def fits(value: Decimal) -> bool:
        if is_money:
            return abs(abs(value) / MILLION - wanted) <= 1
        return abs(abs(value) - wanted) <= Decimal("0.00006")

    if any(fits(figure.value) for figure in results):
        return "right"
    printed = {number(part.printed) for part in case.parts}
    if results or any(abs(f.value) / MILLION not in printed for f in figures):
        return "wrong"
    return "only the parts" if figures else "searched"


def figures(nodes: Nodes, question: str) -> tuple[list[Figure], list[str]]:
    """What the plan leads to without the search, and what the app remarks about it."""
    state: State = {"question": question, "results": {}}
    state.update(nodes.plan(state)[0])
    found: list[Figure] = []
    notes: list[str] = []
    while "answer" not in state and (task := open_task(state)):
        if isinstance(task.step, NarrativeStep):
            break
        node = nodes.facts if task.step.kind == "fact" else nodes.calculate
        results = node(state)[0]["results"]
        state["results"] = {**state["results"], **results}
        found += results[task.id].figures
        notes += results[task.id].notes
    results_only: list[Figure] = [figure for figure in found if not isinstance(figure, Fact)]
    return results_only or found, notes


def report(outcomes: Mapping[int, tuple[Case, Outcome, list[Figure], list[str]]]) -> Iterator[str]:
    sums = Counter(outcome for case, outcome, *_ in outcomes.values() if case.result)
    missing = Counter(outcome for case, outcome, *_ in outcomes.values() if not case.result)
    yield "| Calculations | Right | Only the parts | Text searched | Wrong result |"
    yield "|---|---|---|---|---|"
    yield (
        f"| {sums.total()} | {sums['right']} | {sums['only the parts']} | {sums['searched']}"
        f" | {sums['wrong']} |"
    )
    yield ""
    yield (
        f"A part is no line of the statements: nothing calculated in"
        f" {missing['nothing calculated']} of {missing.total()}."
    )
    yield ""
    yield "| No. | Question | Expected | Given | Outcome |"
    yield "|---|---|---|---|---|"
    for case, outcome, found, notes in outcomes.values():
        given = "<br>".join(f"{f.label}: {f.amount}" for f in found)
        remark = "<br>".join(note for note in notes if note.startswith("Your question"))
        cells = (
            str(case.number),
            case.question,
            f"{case.result} {case.unit}".strip() or "nothing",
            "<br>".join(filter(None, (given, remark))) or "–",  # noqa: RUF001
            f"**{outcome}**" if outcome == "wrong" else outcome,
        )
        yield f"| {' | '.join(cell.replace('|', '/') for cell in cells)} |"


def main() -> int:
    settings = Settings.from_env()
    llm, store = LLM(settings), Store(settings.database)
    if settings.mode != "replay":
        llm.load()
    nodes = Nodes(llm, store, Searcher(llm, Reranker(settings), store))
    outcomes = {}
    for case in cases(sys.argv[1]):
        found, notes = figures(nodes, case.question)
        outcomes[case.number] = (case, judge(case, found), found, notes)
    print("\n".join(report(outcomes)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
