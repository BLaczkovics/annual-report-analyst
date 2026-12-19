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


OTHER = Store(DATABASE).fact("MVM", "total_assets", 2025)
assert OTHER is not None
BOTH = {"f1": FACT, "f2": OTHER}


@pytest.mark.req("GR-5")
@pytest.mark.parametrize(
    "draft",
    [
        "MOL had [f1] and MVM had [f2].",
        "MOL and MVM had [f1] and [f2].",
        "Total assets were [f1] for MOL and [f2] for MVM.",
        "They were [f2] at MVM, and at MOL [f1].",
        "Compared with MVM, MOL had more: [f1].",
        "MOL's were higher. They were [f1] and [f2].",
        "The total of both companies was [f1] and [f2].",
    ],
)
def test_figure_beside_its_own_company_passes(draft: str) -> None:
    assert problems(draft, BOTH) == {}


@pytest.mark.req("GR-5")
@pytest.mark.parametrize(
    ("draft", "reason"),
    [
        ("MOL had [f2], while MVM had [f2].", "[f2] belongs to MVM, not to MOL"),
        ("MOL's were [f2].", "[f2] belongs to MVM, not to MOL"),
        ("They were [f2] for MOL and [f1] for MVM.", "[f2] belongs to MVM, not to MOL"),
        ("MOL had [f1], MVM had [f1].", "[f1] belongs to MOL, not to MVM"),
    ],
)
def test_figure_beside_another_company_is_rejected(draft: str, reason: str) -> None:
    assert list(problems(draft, BOTH).values()) == [reason]


EARLIER = Store(DATABASE).fact("MOL", "total_assets", 2024)
assert EARLIER is not None
YEARS = {"f1": EARLIER, "f2": FACT}


@pytest.mark.req("GR-5")
@pytest.mark.parametrize(
    "draft",
    [
        "They were [f1] in 2024 and [f2] in 2025.",
        "They were [f1] and [f2] in 2024 and 2025, respectively.",
        "In 2025 they were [f2], after [f1] in 2024.",
        "They were [f1] for MOL in 2024, and [f2] at the end of 2025.",
        "They went from [f1] to [f2] between 2024 and 2025.",
        "They were [f1] (2024) and [f2] (2025).",
    ],
)
def test_figure_beside_its_own_year_passes(draft: str) -> None:
    assert problems(draft, YEARS) == {}


@pytest.mark.req("GR-5")
@pytest.mark.parametrize(
    ("draft", "reason"),
    [
        ("They were [f1] in 2024 and [f1] in 2025.", "[f1] is for 2024, not for 2025"),
        ("They were [f2] for MOL in 2024.", "[f2] is for 2025, not for 2024"),
        ("They were [f2] (2024).", "[f2] is for 2025, not for 2024"),
    ],
)
def test_figure_beside_another_year_is_rejected(draft: str, reason: str) -> None:
    assert list(problems(draft, YEARS).values()) == [reason]
