"""What the last review of the verifier found, and what the third set of sentences showed."""

import pytest

from analyst.quotes import is_quoted, whole_sentence
from analyst.verify import problem
from tests.unit.test_support import finding, row

LOSSES = """HUF billion
EBITDA FY 2025 FY 2024 Ch %
Upstream 398.7 402.1 (1)
Circular Economy Services (11.3) (20.3) (44)
Consumer Services 37.2 (37.5) n.a.
Net sales 3,814.1 4,533.7 (16)"""
EXPIRY = """Expiry of unrecognised tax loss 2025 2024
HUF million
2028 887,261 924,647
2029 774,852 196"""
TWO_YEARS = """HUF million 2025 2024
Net deferred tax liability (6,752) (42,294)
Net investment hedge, net of tax (19,557) 18,626
Tax losses without an asset 160,385 96,723"""
TEXT = {
    "volume": "Production rose by 1%, resulting in an average of 94.7 mboepd for the year.",
    "gwh": "The volume purchased fell by 14 GWh.",
    "stake": "As of 17 December 2025, FGSZ became an investor of CEEGEX.",
    "until": "In December 2025, the derogation was prolonged until 5 June 2026.",
    "staff": "Material costs rose by HUF 6.8 billion, while staff costs increased by HUF 5.1 bn.",
    "both": "System operator costs decreased by HUF 61.0 billion due to the fall in prices, while"
    " staff costs increased by HUF 1.4 billion.",
    "margin": "Non-fuel turnover grew by 11% while margin rose by 12%.",
    "shares": "The par value of the shares is HUF 22,986 million (31 December 2024: HUF 23,236"
    " million).",
    "flow": "Cash flow amounted to HUF 501.1 billion, which is HUF 737.4 billion down on 2024.",
    "decree": "The amendment to the decree resulted in a change in the universal margin rates.",
    "claims": "The value of the expected claims is HUF 17,320 million.",
    "iron": "The companies had HUF 26 million profit after tax.",
    "fx": "The reserve has increased due to HUF weakening against EUR and USD.",
    "raise": "The Company increased its stake of 51% to 74,8% in 2025.",
    "given": "Bank guarantees of 20.58 EUR million were given.",
    "range": "The tax rate is between 10 and 17%.",
}


@pytest.mark.req("GR-4", "WW-3")
@pytest.mark.parametrize(
    ("text", "quote", "sentence"),
    [
        (LOSSES, row(LOSSES, "Circ"),
         "Circular Economy Services' EBITDA rose from HUF -20.3 billion"
         " to HUF -11.3 billion."),
        (LOSSES, row(LOSSES, "Circ"), "The EBITDA loss of Circular Economy Services fell in 2025."),
        (LOSSES, row(LOSSES, "Cons"), "Consumer Services' EBITDA improved in 2025."),
        (EXPIRY, row(EXPIRY, "2028"), "At the end of 2025 MVM had unrecognised tax losses of"
         " HUF 887.3 billion that will expire in 2028."),
        (TWO_YEARS, row(TWO_YEARS, "Tax"),
         "Tax losses without an asset grew to HUF 160.4 billion."),
        *((TEXT[name], TEXT[name], sentence) for name, sentence in (
            ("staff", "Staff costs rose by HUF 5.1 billion in 2025."),
            ("both", "Staff costs increased by HUF 1.4 billion."),
            ("shares", "The par value of the shares fell to HUF 22,986 million."),
            ("fx", "The reserve grew because the forint weakened against the euro and the dollar."),
            ("raise", "The company raised its stake from 51% to 74.8% in 2025."),
            ("given", "MVM had given bank guarantees of EUR 20.6 million."),
            ("range", "The tax rate is between 10% and 17%."),
        )),
    ],
)  # fmt: skip
def test_right_sentence_is_not_stopped(text: str, quote: str, sentence: str) -> None:
    assert problem(finding(text, quote, sentence)) is None


@pytest.mark.req("GR-4", "GR-5", "WW-3")
@pytest.mark.parametrize(
    ("text", "quote", "sentence", "reason"),
    [
        (LOSSES, row(LOSSES, "Circ"),
         "Circular Economy Services' EBITDA fell from HUF -20.3 billion"
         " to HUF -11.3 billion.", "other way"),
        (LOSSES, row(LOSSES, "Cons"), "Consumer Services' EBITDA fell in 2025.", "other way"),
        (LOSSES, row(LOSSES, "Net s"), "Net sales were 3,814.1% in 2025.", "no percentage"),
        (EXPIRY, row(EXPIRY, "2028"),
         "Tax losses of HUF 924,647 million expire in 2028.", "of 2024"),
        (EXPIRY, row(EXPIRY, "2028"), "Tax losses of EUR 887,261 million expire in 2028.", "EUR"),
        (TWO_YEARS, row(TWO_YEARS, "Net d"),
         "Net deferred tax liability fell by HUF 6,752 million.",
         "not the size"),
        (TWO_YEARS, row(TWO_YEARS, "Net i"), "The net investment hedge had an after-tax gain of"
         " HUF 19,557 million.", "opposite"),
        *((TEXT[name], TEXT[name], sentence, reason) for name, sentence, reason in (
            ("volume", "Production averaged HUF 94.7 billion in 2025.", "HUF"),
            ("volume", "Production averaged 94.7% in 2025.", "%"),
            ("gwh", "The volume purchased fell by 14%.", "%"),
            ("gwh", "The volume purchased fell by HUF 14 billion.", "HUF"),
            ("stake", "FGSZ became an investor of CEEGEX on 17 December 2024.", "2024"),
            ("until", "The derogation was prolonged until 5 June 2025.", "June 2025"),
            ("staff", "Staff costs rose by HUF 5.1 billion in 2024.", "2024"),
            ("both", "System operator costs increased due to the rise in prices.", "opposite"),
            ("margin", "Non-fuel turnover declined by 11% while margin rose by 12%.", "opposite"),
            ("shares", "The par value of the shares rose to HUF 22,986 million.", "other way"),
            ("flow", "Cash flow fell to HUF 501.1 billion from HUF 737.4 billion.", "change"),
            ("decree", "The universal margin rates changed because of lower wholesale gas prices.",
             "connect"),
            ("claims", "The expected claims are at least HUF 17.3 billion.", "at least"),
            ("iron", "The companies had a loss after tax of HUF 26 million.", "not negative"),
        )),
    ],
)  # fmt: skip
def test_planted_error_is_caught(text: str, quote: str, sentence: str, reason: str) -> None:
    assert reason in str(problem(finding(text, quote, sentence)))


GAS = """Breakdown of revenue
Electricity
HUF million 2025 2024
Hungary 310,000 280,000
Natural gas
HUF million 2025 2024
Romania 52,000 61,000"""
PENALTY = """MOL took part in the tender for the new storage site in 2025.
Based on the opinion of the legal advisors, the Group
does not expect that it will be obliged to
pay a penalty of HUF 5 billion to the authority."""


@pytest.mark.req("GR-4")
@pytest.mark.parametrize(
    ("text", "quote", "expected"),
    [
        (GAS, "Electricity\nRomania 52,000 61,000", False),  # the heading of another table
        (GAS, "Natural gas\nRomania 52,000 61,000", True),
        (GAS, "Electricity\nHungary 310,000 280,000", True),
        (PENALTY, "\n".join(PENALTY.splitlines()[1::2]), False),  # "does not expect" is left out
        ("Production of bio-\nMeroco a.s. 25% 286 396", "Meroco a.s. 25% 286 396", True),
    ],
)
def test_separate_lines_are_a_quote_only_if_they_belong_together(
    text: str, quote: str, expected: bool
) -> None:
    assert is_quoted(finding(text, quote, "x")) is expected


@pytest.mark.req("GR-4", "GR-5")
def test_long_sentence_keeps_its_not() -> None:
    long = f"MOL, {', '.join(['having considered one more matter of the list'] * 14)}, does not"
    text = f"{long} expect to pay a penalty."
    assert whole_sentence(text, "expect to pay a penalty.") == text
    assert whole_sentence(text.replace("does not", "does"), "expect to pay a penalty.") != text


@pytest.mark.req("GR-4", "WW-3")
@pytest.mark.parametrize(
    ("sentence", "stopped"),
    [
        ("The tender was opened in December 2025.", True),
        ("The tender was opened in May 2025.", True),
        ("At 31 December 2025, the tender was open.", False),  # the end of the year of the report
        ("At the end of December 2025, the tender was open.", False),
    ],
)
def test_december_is_checked_like_other_months(sentence: str, stopped: bool) -> None:
    quote = "The tender was open at the end of 2025."
    assert ("is not in the quote" in str(problem(finding(quote, quote, sentence)))) is stopped


@pytest.mark.req("GR-4")
def test_bullets_are_sentences_of_their_own() -> None:
    text = "MOL has not applied:\no IFRS 18 Presentation (effective 2027);\no IFRS 19 Disclosures."
    quote = "IFRS 18 Presentation (effective 2027);"
    assert "not" not in whole_sentence(text, quote)


@pytest.mark.req("GR-4")
def test_row_that_stands_in_two_tables_is_read_where_it_was_quoted() -> None:
    text = "Costs in 2024 2023\nTotal 100 90\nSales in 2025 2024\nTotal 100 90"
    quote = "Sales in 2025 2024\nTotal 100 90"
    assert problem(finding(text, quote, "Total sales were 100 in 2025.")) is None


@pytest.mark.req("GR-4")
def test_mvm_has_no_upstream_segment() -> None:
    quote = "EBITDA from the Serbian market presence totalled HUF 6.0 billion."
    sentence = "MVM's EBITDA from the Serbian market was HUF 6.0 billion."
    found = finding(quote, quote, sentence, section="Upstream activities", company="MVM")
    assert problem(found) is None


@pytest.mark.req("GR-4")
def test_indicators_in_a_quote_do_not_allow_an_added_meaning() -> None:
    quote = (
        "Of the indicators in the contracts, the ratio of debt to assets shall be lower than 0.9."
    )
    sentence = "The ratio of debt to assets shall be lower than 0.9, indicating strong compliance."
    assert "adds a meaning" in str(problem(finding(quote, quote, sentence)))
