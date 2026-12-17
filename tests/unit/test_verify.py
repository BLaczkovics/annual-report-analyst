"""Each check on a draft, with a passing and a failing case."""

from pathlib import Path

import pytest

from analyst.store import Store
from analyst.verify import problems

DATABASE = Path(__file__).parents[2] / "data" / "analyst.duckdb"
FACT = Store(DATABASE).fact("MOL", "total_assets", 2025)
assert FACT is not None
FACTS = {"f1": FACT}


@pytest.mark.parametrize(
    "draft", ["In 2025 MOL's total assets were [f1].", "They were [f1], up from 2024. A good year."]
)
def test_supported_drafts_pass(draft: str) -> None:
    assert problems(draft, FACTS) == {}


@pytest.mark.parametrize(
    ("draft", "reason"),
    [
        ("They were [f2].", "[f2] does not exist"),
        ("They were HUF 8,193,438 million.", "typed as a number"),
        ("They were [f1], or 12% more.", "typed as a number"),
        ("They were very high.", "it uses none of the figures"),
    ],
)
def test_unsupported_drafts_are_rejected(draft: str, reason: str) -> None:
    (found,) = problems(draft, FACTS).values()
    assert reason in found


def test_failed_figure_is_rejected() -> None:
    failed = {"f1": FACTS["f1"].model_copy(update={"status": "failed"})}
    assert "must not be used" in problems("They were [f1].", failed)["They were [f1]."]


def test_only_the_wrong_sentence_is_named() -> None:
    assert list(problems("They were [f1]. That is 5 more.", FACTS)) == ["That is 5 more."]
