"""Each check on a sentence about a passage, with a passing and a failing case."""

import pytest

from analyst.quotes import is_quoted, whole_sentence
from analyst.types import Finding, Passage, Reading
from analyst.verify import adds_nothing, problem, problems, says_the_same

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
        (REVENUE, "MVM's revenue rose by HUF 9.5 million.", "does not say HUF million"),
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
        ("Revenue rose by HUF 9.5 billion", REVENUE),
        ("Total 19,993", "Total 19,993 19,325"),
        ("not in there", "not in there"),
    ],
)
def test_quote_is_shown_as_a_whole_sentence(quote: str, whole: str) -> None:
    """ "expect to pay any penalty" was quoted, and "does not" stood before it."""
    assert whole_sentence(TEXT, quote) == whole


TABLE = (
    "Sales 2025 2024\nRefined 18,602 17,759\no/w petrol 4,155 4,686\n31 December 317 843\nNo loan"
)


@pytest.mark.parametrize("row", TABLE.splitlines()[1:4])
def test_row_of_a_table_is_a_whole_quote(row: str) -> None:
    """Rows below were added, and with them numbers that belong to something else."""
    assert is_quoted(finding(row, "x", TABLE))
    assert whole_sentence(TABLE, row) == row


CHANGES = (
    "Million HUF 2025 2024 Change\nNet sales revenue 247,746 225,068 +22,678 +10\n"
    "EBITDA 26,955 34,802 -7,847 -23\nImpairment - 317\nLoans n.a. 12\n"
    "Upstream -636/+636 -633/+633\nEmployees 4,512\nStations 1,020\nMVM sold one plant."
)


@pytest.mark.req("GR-4")
@pytest.mark.parametrize("row", CHANGES.splitlines()[1:8])
def test_row_with_signs_dashes_or_one_number_is_whole(row: str) -> None:
    """The EBITDA of the next row passed the check as the revenue."""
    assert whole_sentence(CHANGES, row) == row


@pytest.mark.req("GR-4")
@pytest.mark.parametrize("quote", ["12. Restricted cash", "2025 2024"])
def test_table_is_not_added_to_its_heading(quote: str) -> None:
    text = "12. Restricted cash\n2025 2024\nGrants 7,936 18,540\nFees 2,572 19,069\nIt fell."
    assert whole_sentence(text, quote) == quote


def test_sentence_whose_lines_end_in_numbers_is_no_table() -> None:
    text = (
        "It is so. MOL did not lower its loans of HUF 385\nmillion and bonds of EUR 650\nmillion."
    )
    whole = " ".join(text.split()).partition(". ")[2]
    assert whole_sentence(text, "lower its loans of HUF 385") == whole


@pytest.mark.req("GR-4")
@pytest.mark.parametrize("gap", ["-", "-\n", ""])
def test_quote_does_not_begin_inside_a_word(gap: str) -> None:
    """ "Non-current liabilities" was quoted as "Current liabilities"."""
    text = f"Non{gap}current liabilities are up by HUF 162.7 billion."
    quote = "Current liabilities are up by HUF 162.7 billion."
    assert not is_quoted(finding(quote, "x", text))
    assert is_quoted(finding(quote, "x", f"{text} {quote}"))


@pytest.mark.req("GR-4")
@pytest.mark.parametrize(
    ("text", "quote"),
    [
        (
            "MOL spent more. In 2023 HUF 43,177 million was used up for several projects.",
            "HUF 43,177 million was used up for several projects.",
        ),
        (
            "It is so. If this is unjustified, the Mining Authority will impose the royalty.",
            "Mining Authority will impose the royalty.",
        ),
        (
            "It is so. If the lower production is unjustified in the opinion of the state, the\n"
            "Mining Authority will impose the royalty.",
            "Mining Authority will impose the royalty.",
        ),
    ],
)
def test_beginning_of_a_sentence_is_not_lost(text: str, quote: str) -> None:
    begun = " ".join(text.split()).partition(". ")[2]
    assert whole_sentence(text, quote) == begun


def test_heading_is_not_added_to_a_sentence() -> None:
    text = "Total 5 6\nLiquidity\nMOL has enough cash.\nMVM has more."
    assert whole_sentence(text, "MOL has enough cash.") == "MOL has enough cash."
    assert whole_sentence(text, "MVM has more.") == "MVM has more."


@pytest.mark.parametrize(
    ("one", "other", "same"),
    [
        (
            "Demand and sales in Slovakia decreased.",
            "Demand and sales in Croatia decreased.",
            False,
        ),
        ("Demand and sales increased.", "Demand and sales decreased.", False),
        ("Sales in Slovakia rose by 5%.", "Sales in Croatia rose by 5%.", False),
        ("MOL's sales rose by 5%.", "Sales rose by 5%.", True),
        ("MOL sold the plant.", "The plant was sold by MOL.", True),
    ],
)
def test_only_a_repetition_is_left_out(one: str, other: str, same: bool) -> None:
    assert says_the_same(one, other) == same
    assert says_the_same(other, one) == same


def test_exception_after_a_comma_is_not_lost() -> None:
    text = "The tax is assessed at 31%, except for 2024, when it is 41%. It is due in May."
    assert whole_sentence(text, "The tax is assessed at 31%") == text.split(" It")[0]


def test_very_long_sentence_is_not_added() -> None:
    text = f"MOL expects {'very ' * 200}much."
    assert whole_sentence(text, "MOL expects") == "MOL expects"


@pytest.mark.req("GR-4")
@pytest.mark.parametrize(
    "quote", ["Total 19,993 19,325\nTotal 99 98", "Revenue rose by HUF 9", "93 19,325"]
)
def test_invented_row_or_half_a_number_is_no_quote(quote: str) -> None:
    assert not is_quoted(finding(quote, "x"))


@pytest.mark.req("GR-4")
@pytest.mark.parametrize(
    ("text", "sentence", "reason"),
    [
        ("Paks ran without an outage.", "Paks ran with an outage.", "without"),
        (REVENUE, "MVM's revenue was HUF 9.5 billion.", "size of a change"),
        (REVENUE, "MVM's revenue rose by 9.5 thousand.", "thousand"),
        (REVENUE, "MVM's revenue rose by USD 9.5 billion.", "USD"),
        ("Revenue rose by HUF 5 million.", "Revenue rose by HUF 5 billion.", "billion"),
    ],
)
def test_each_check_works_on_its_own(text: str, sentence: str, reason: str) -> None:
    assert reason in str(problem(finding(text, sentence, text)))


def test_only_the_wrong_sentence_is_named() -> None:
    right, wrong = finding(REVENUE, "It rose."), finding(REVENUE, "It rose by 5.")
    reading = Reading(stated="yes", not_stated="", findings=[right, wrong])
    assert problems(reading) == {"It rose by 5.": "5 is not in the quote"}


def test_nothing_is_checked_that_is_not_shown() -> None:
    wrong = finding(REVENUE, "It rose by 5.")
    assert problems(Reading(stated="no", not_stated="", findings=[wrong])) == {}


GAS = (
    "Storage revenues increased by HUF 9.5 billion, mainly due to the higher fee income. "
    "Revenue from gas distribution decreased by HUF 1.3 billion."
)


@pytest.mark.parametrize(
    ("earlier", "later", "same"),
    [
        (
            "Profit decreased by 8% in 2025 compared to 2024.",
            "Profit decreased by 8% in 2025.",
            True,
        ),
        (
            "Storage revenue increased by HUF 9.5 billion mainly due to higher fee income, while"
            " revenue from gas distribution decreased by HUF 1.3 billion.",
            "MVM reported that storage revenues increased by HUF 9.5 billion mainly due to higher"
            " fee income.",
            True,
        ),
        (
            "Storage revenue increased by HUF 9.5 billion.",
            "Storage revenue increased by HUF 9.5 billion mainly due to higher fee income.",
            False,
        ),
        (
            "Storage revenue increased by HUF 9.5 billion.",
            "Gas distribution revenue decreased by HUF 1.3 billion.",
            False,
        ),
        ("Profit rose by 8% in 2024.", "Profit rose by 8% in 2025.", False),
    ],
)
def test_a_part_of_an_earlier_sentence_is_a_repetition(
    earlier: str, later: str, same: bool
) -> None:
    quote = GAS if "torage" in earlier else "Profit 517.3 563.1 (8)"
    assert adds_nothing(later, earlier, quote) == same
