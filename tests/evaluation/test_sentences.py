"""The verifier on real sentences of the model and on planted errors of every kind."""

from collections import Counter

import pytest

from analyst.store import Store
from evaluation.sentences import DATABASE, Checked, check, table

KINDS = {
    "year", "sign", "unit", "table", "direction", "change", "swap", "subject", "cause",
    "arithmetic", "limit", "negation", "addition",
}  # fmt: skip


@pytest.fixture(scope="module")
def checked() -> list[Checked]:
    return check("open", Store(DATABASE))


@pytest.mark.req("GR-4", "GR-5", "WW-3")
def test_planted_errors_of_every_kind_are_caught(checked: list[Checked]) -> None:
    planted = [c for c in checked if c.judged.by == "planted" and not c.judged.right]
    caught = Counter(c.judged.error for c in planted if c.reason)
    assert {c.judged.error for c in planted} == KINDS
    assert len(planted) == 6 * len(KINDS)
    # Not caught: two names exchanged, "five-year term" and "floating-rate" added
    assert {kind: caught[kind] for kind in KINDS if caught[kind] < 6} == {"swap": 5, "addition": 4}


@pytest.mark.req("GR-4", "WW-3")
def test_errors_that_the_model_really_made_are_caught(checked: list[Checked]) -> None:
    wrong = [c for c in checked if c.judged.by == "model" and not c.judged.right]
    assert len(wrong) == 47
    assert sum(c.reason is not None for c in wrong) >= 38


@pytest.mark.req("GR-4", "WW-3")
def test_few_right_sentences_are_stopped(checked: list[Checked]) -> None:
    """One that is stopped costs a second draft. After that, the words of the report are shown."""
    right = [c for c in checked if c.judged.right]
    assert len(right) == 214
    assert sum(c.reason is not None for c in right) <= 35


def test_table_counts_every_sentence(checked: list[Checked]) -> None:
    lines = list(table(checked))
    assert sum(int(line.split("|")[2]) for line in lines[2:6]) == len(checked)
