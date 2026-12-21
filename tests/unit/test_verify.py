"""Each check on a sentence about a passage, with a passing and a failing case."""

import pytest

from analyst.types import Finding, Passage, Reading
from analyst.verify import is_quoted, problem, problems, whole_sentence

TEXT = (
    "Nuclear energy The amount of EBITDA from nuclear energy was HUF 7.4 billion down on the"
    " prior-year figure. Revenue rose by HUF 9.5 billion, mainly due to a higher fee income."
    " The Group’s head- count was 19,993. The net debt ratio shall be lower than 0.9.\n"  # noqa: RUF001
    "Staff category 2025 2024\nManual 6,328 6,390\nTotal 19,993 19,325\n"
    "Sales reached HUF 402.1bn, and costs 2.0 bn. The non-\nfuel share was 36%."
    " The Group does not expect to pay a penalty. The Group complied with all covenants."
    " Trade brought HUF 1,121.7 bn."
)


def finding(quote: str, sentence: str, text: str = TEXT) -> Finding:
    passage = Passage(
        id="p1", company="MVM", report="MVM annual report 2025", year=2025, kind="commentary",
        section="Results", text=text, page_pdf=216, page_printed=216, score=0.5,
    )  # fmt: skip
    return Finding(passage=passage, quote=quote, sentence=sentence)


REVENUE = "Revenue rose by HUF 9.5 billion, mainly due to a higher fee income."
NUCLEAR = "The amount of EBITDA from nuclear energy was HUF 7.4 billion down on the prior-year"


@pytest.mark.req("GR-4", "UI-9")
@pytest.mark.parametrize(
    ("quote", "sentence"),
    [
        (REVENUE, "MVM's revenue rose by HUF 9.5 billion in 2025 due to a higher fee income."),
        ("The Group's headcount was 19,993.", "MVM had 19993 employees on 31 December 2025."),
        ("Staff category 2025 2024\nTotal 19,993 19,325", "MVM had 19,325 employees in 2024."),
        (NUCLEAR, "MVM's EBITDA from nuclear energy fell by HUF 7.4 billion."),
        ("The net debt ratio shall be lower than 0.9...", "MVM's ratio has to be lower than 0.9."),
        (
            "Sales reached HUF 402.1bn, and costs 2.0 bn.",
            "MVM's sales were HUF 402.1 billion, and costs 2 billion.",
        ),
        ("The non-\nfuel share was 36%.", "MVM's non-fuel share was 36%."),
        ("The Group does not expect to pay a penalty.", "MVM expects no penalty."),
    ],
)
def test_sentence_that_repeats_its_quote_passes(quote: str, sentence: str) -> None:
    assert problem(finding(quote, sentence)) is None


@pytest.mark.req("GR-4", "GR-5")
@pytest.mark.parametrize(
    ("quote", "sentence", "reason"),
    [
        ("Revenue rose by HUF 9.6 billion", "It rose.", "not in the passage word for word"),
        ("", "MVM is large.", "not in the passage word for word"),
        (REVENUE, "", "the sentence is empty"),
        (REVENUE, "MVM's revenue rose by HUF 9.6 billion.", "9.6 is not in the quote"),
        (REVENUE, "MVM's revenue rose, and it had 19,993 staff.", "19,993 is not in the quote"),
        (REVENUE, "MVM's revenue rose in 2019.", "2019 is not in the quote"),
        (REVENUE, "MVM's revenue rose by EUR 9.5 billion.", "does not say EUR"),
        (REVENUE, "MVM's revenue rose by HUF 9.5 million.", "does not say million"),
        (REVENUE, "MVM's revenue rose, indicating strength.", "'indicating' adds a meaning"),
        (REVENUE, "MVM's revenue fell by HUF 9.5 billion.", "the opposite direction"),
        (NUCLEAR, "EBITDA from nuclear energy was HUF 7.4 billion.", "the size of a change"),
        ("The Group does not expect to pay a penalty.", "MVM expects a penalty.", "'not'"),
        (
            "The Group complied with all covenants.",
            "MVM did not comply with its covenants.",
            "'not'",
        ),
        ("21.7 bn", "MVM's trade brought HUF 21.7 bn.", "not in the passage word for word"),
    ],
)
def test_sentence_that_says_something_else_is_rejected(
    quote: str, sentence: str, reason: str
) -> None:
    assert reason in str(problem(finding(quote, sentence)))


@pytest.mark.req("GR-5")
def test_end_of_a_sentence_is_no_quote() -> None:
    """A passage began with "due to increased demand", and that became the reason for a fall."""
    cut = finding("due to increased demand.", "Demand was the reason.", "due to increased demand.")
    assert problem(cut) == "the quote is only the end of a sentence"
    assert not is_quoted(cut)


def test_heading_with_a_letter_is_not_the_end_of_a_sentence() -> None:
    table = "b) Sales by area\n2024 2023\nHungary 2,599 2,512"
    assert problem(finding(table, "MVM's sales in Hungary were 2,599 in 2024.", table)) is None


@pytest.mark.req("GR-4")
@pytest.mark.parametrize(
    ("quote", "whole"),
    [
        ("expect to pay a penalty", "The Group does not expect to pay a penalty."),
        ("The Group does not expect", "The Group does not expect to pay a penalty."),
        ("Total 19,993 19,325", "Total 19,993 19,325"),
        ("Revenue rose by HUF 9.5 billion", "Revenue rose by HUF 9.5 billion"),
        ("not in there", "not in there"),
    ],
)
def test_quote_is_shown_as_a_whole_sentence(quote: str, whole: str) -> None:
    """ "expect to pay any penalty" was quoted, and "does not" stood before it."""
    assert whole_sentence(TEXT, quote) == whole


def test_only_the_wrong_sentence_is_named() -> None:
    right, wrong = finding(REVENUE, "It rose."), finding(REVENUE, "It rose by 5.")
    reading = Reading(stated="yes", not_stated="", findings=[right, wrong])
    assert problems(reading) == {"It rose by 5.": "5 is not in the quote"}


def test_nothing_is_checked_that_is_not_shown() -> None:
    wrong = finding(REVENUE, "It rose by 5.")
    assert problems(Reading(stated="no", not_stated="", findings=[wrong])) == {}
