"""The questions that need a calculation: their expected results, and how an answer is judged."""

from decimal import Decimal
from pathlib import Path

import duckdb
import pytest

from analyst.store import Store
from analyst.types import Fact
from evaluation.questions import load
from evaluation.sums import Case, cases, judge, number, recalculated

DATABASE = Path(__file__).parents[2] / "data" / "analyst.duckdb"
ALL = [*cases("first"), *cases("second")]


@pytest.mark.req("TL-6")
def test_expected_results_follow_from_figures_of_the_reports() -> None:
    rows = duckdb.connect(str(DATABASE), read_only=True).execute(
        "SELECT r.company, f.label, f.year, abs(f.value) / f.scale FROM facts f"
        " JOIN reports r ON r.id = f.report_id"
    )
    printed = {(c, label, year, round(Decimal(v), 2)) for c, label, year, v in rows.fetchall()}
    for case in ALL:
        for part in case.parts:
            value = round(number(part.printed), 2)
            assert (part.company, part.label, part.year, value) in printed, case.number
        if case.result:
            assert abs(abs(recalculated(case)) - number(case.result)) < Decimal("0.00006")


@pytest.mark.req("TL-6")
def test_no_question_is_one_of_the_evaluation() -> None:
    assert not {q.question for q in load()} & {case.question for case in ALL}
    assert len({case.number for case in ALL}) == len(ALL)


@pytest.mark.req("TL-6")
def test_judging() -> None:
    store = Store(DATABASE)
    case = Case.model_validate(
        {
            "number": 1,
            "question": "",
            "result": "1,674,344",
            "unit": "HUF million",
            "parts": [
                {"role": "plus", "company": "MOL", "label": "", "year": 2025, "printed": "780,213"},
                {"role": "plus", "company": "MOL", "label": "", "year": 2025, "printed": "894,131"},
            ],
        }
    )
    facts = [store.fact("MOL", item, 2025) for item in ("inventories", "receivables", "cash")]
    parts = [fact for fact in facts if isinstance(fact, Fact)]
    assert judge(case, []) == "searched"
    assert judge(case, parts[:2]) == "only the parts"
    assert judge(case, parts) == "wrong", "cash is no part of it"
    assert judge(case.model_copy(update={"result": ""}), parts) == "nothing calculated"
