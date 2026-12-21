"""A sentence about a quote: every kind of error, each next to a sentence that is right."""

import pytest

from analyst.compose import shown
from analyst.types import Finding, Passage
from analyst.verify import problem

SEGMENTS = """KEY FINANCIAL DATA BY BUSINESS SEGMENTS
EBITDA excl. special items (HUF bn) (USD mn)
HUF billion USD million
FY 2025 FY 2024 Ch. % FY 2025 FY 2024 Ch. %
Upstream 353.9 414.0 (15) 998 1,136 (12)
Consumer Services 324.2 271.0 20 927 743 25
Circular Economy Services (29.0) (33.4) (13) (85) (88) (3)
Capital expenditures HUF billion USD million
HUF billion USD million
FY 2025 FY 2024 Ch. % FY 2025 FY 2024 Ch. %
Upstream 144.9 115.8 25 416 316 32"""

BALANCE = """1.3. Assets
HUF million
31.12.2025 31.12.2024 Change Change %
Cash and cash equivalents 271,030 297,501 -26,471 -9
Dividends paid -345,047 -141,068 -203,979 +145
Retail 37,284 -37,524 +74,808 +199
Non-current assets held for sale 927 30,820 -29,893 -97"""

PRODUCTION = """Production (mboepd) 2025 2024
Crude oil 35.1 34.0
Hungary 11.5 10.0
Croatia 10.2 10.9
Natural gas 37.0 37.7
Hungary 21.6 21.3
Croatia 11.3 11.9
Diesel (kt) 11,617 11,181"""

RISK = """Total Oil Gas Other
Past due 87,989 44,306 43,683 97,031 44,873 52,158"""

COSTS = """1.1. Income Statement
HUF million
2025 2024 Change Change %
Staff costs 335,856 307,447 +28,409 +9
Net sales revenue 3,814,054 4,533,736 -719,682 -16
Current provisions 51,555 55,663 -4,108 -7
Non-current provisions 61,555 65,663 -4,108 -6"""

MOVES = """Land Plant Other Total
Balance at 1 January 2024 100 200 50 350
Depreciation 6 16 16 38
Balance at 31 December 2024 94 184 34 312
Depreciation 7 17 17 41
Balance at 31 December 2025 87 167 17 271"""

STAKES = """Associates 31.12.2025 31.12.2024
Duna Zrt. 25.00% 6,360 25.00% 7,019
Income tax effect 72 311
Hungarian retail network 7,972 7,972
Slovak retail network 8,076 8,594"""

FINANCE = """2025 2024
Interest received 300,000 400,000
Total 361,931 422,534
Interest paid 200,000 300,000
Total 261,931 322,534"""

MORE = (
    "The hedge was - HUF 62,811 million at the end of 2025. The bonds (as at 31 December 2025:"
    " HUF 488,890 million and as at 31 December 2024: HUF 585,126 million) reduce the risk."
    " The rates are in a range of 5.1% and 22.5% in all countries. The group supplies nearly"
    " 1.7 million customers. Chinese makers exported 7.1 million cars. Costs are up to 35% lower."
    " The group must settle its liability by surrendering allowances. The tax was abolished from"
    " 2025. The Group does not reduce the carrying amount of the asset by the grants, but"
    " recognises them as deferred income. EBITDA reached HUF 73.8 bn after a 17% decrease from"
    " 2024. Joint control exists as the relevant activities require unanimous consent."
    " Other income grew by HUF 29.8 billion because of a compensation."
)

TEXT = (
    "Electricity costs fell by HUF 84.6 billion due to the lower prices, while gas costs dropped"
    " by HUF 607.0 billion because of lower volumes. System expenses decreased by HUF 32.6 billion."
    " Equity totals HUF 2,169.4 billion, which is higher by HUF 232.6 billion than in 2024."
    " HUF 102,638 million relates to operations in Hungary and HUF 64,552 million to Croatia."
    " The Committee holds meetings at least twice a year. The ratio has to be below 0.9."
    " Impairment has a maximum amount of 100%."
    " The standards are not expected to have a significant impact, and were not adopted."
    " MOL owns 25% of Meroco, a biodiesel producer in Slovakia."
    " Sales of heat were 3,950 TJ. The new segment reported a negative EBITDA of HUF 20.3 bn."
    " Imports covered 23.98% of consumption, compared to 25.4% in 2024."
    " The bank loan of EUR 400 million was signed in 2025."
)


def finding(
    text: str, quote: str, sentence: str, section: str = "Results", company: str = "MOL"
) -> Finding:
    passage = Passage(
        id="p1", company=company, report=f"{company} annual report 2025", year=2025,
        kind="commentary", section=section, text=text, page_pdf=9, page_printed=9, score=0.5,
    )  # fmt: skip
    return Finding(passage=passage, quote=quote, sentence=sentence)


def row(text: str, name: str, nth: int = 0) -> str:
    return [line for line in text.splitlines() if line.startswith(name)][nth]


def said(text: str, part: str) -> str:
    return next(one.strip(" .") + "." for one in text.split(". ") if part in one)


UPSTREAM, CAPEX = row(SEGMENTS, "Upstream"), row(SEGMENTS, "Upstream", 1)
RETAIL, WASTE = row(SEGMENTS, "Consumer"), row(SEGMENTS, "Circular")
CASH, PAID = row(BALANCE, "Cash"), row(BALANCE, "Dividends")


@pytest.mark.req("GR-4", "WW-3")
@pytest.mark.parametrize(
    ("text", "quote", "sentence"),
    [
        (BALANCE, CASH, "MOL held HUF 271.0 billion of cash at the end of 2025."),
        (BALANCE, CASH, "MOL's cash was HUF 297,501 million at the end of 2024."),
        (BALANCE, CASH, "MOL's cash fell by 9% to HUF 271,030 million in 2025."),
        (BALANCE, CASH, "Cash fell from HUF 297.5 billion to HUF 271.0 billion."),
        (BALANCE, PAID, "MOL paid dividends of HUF 345.0 billion in 2025."),
        (BALANCE, PAID, "Dividends paid rose by 145% in 2025."),
        (BALANCE, row(BALANCE, "Non-c"), "Assets held for sale fell to HUF 0.9 billion in 2025."),
        (SEGMENTS, RETAIL, "Consumer Services' EBITDA was USD 927 million in 2025."),
        (SEGMENTS, WASTE, "The loss of Circular Economy Services narrowed to HUF 29.0 billion."),
        (SEGMENTS, CAPEX, "The capital expenditure of Upstream rose by 25% in 2025."),
        (PRODUCTION, row(PRODUCTION, "Croatia", 1), "Croatia produced 11.3 of natural gas."),
        (PRODUCTION, row(PRODUCTION, "Diesel"), "MOL sold 11,617 kt of diesel in 2025."),
        (TEXT, said(TEXT, "Electr"), "Electricity costs fell by HUF 84.6 billion."),
        (TEXT, said(TEXT, "Equity"), "MOL's equity rose by HUF 232.6 billion."),
        (TEXT, said(TEXT, "Hungary"), "HUF 64,552 million relates to Croatia."),
        (TEXT, said(TEXT, "Committee"), "The Committee meets no fewer than two times a year."),
        (TEXT, said(TEXT, "Impairment"), "Impairment is 100% at most."),
        (TEXT, said(TEXT, "Meroco"), "MOL owns 25% of Meroco in Slovakia."),
        (TEXT, said(TEXT, "Imports"), "Imports covered about 24% of consumption in 2025."),
        (TEXT, said(TEXT, "Imports"), "Imports made up 25.4% of consumption a year earlier."),
        (TEXT, said(TEXT, "negative"), "The new segment had an EBITDA loss of HUF 20.3 billion."),
        (COSTS, row(COSTS, "Net"), "MVM's net sales revenue was HUF 3.8 trillion in 2025."),
        (COSTS, row(COSTS, "Staff"), "Staff costs rose by HUF 28.4 billion."),
        (MOVES, row(MOVES, "Dep"), "The depreciation was 38 in total in 2024."),
        (MOVES, row(MOVES, "Dep", 1), "The depreciation was 41 in total in 2025."),
        (MOVES, row(MOVES, "Bal", 2), "The balance was 271 at the end of 2025."),
        (STAKES, row(STAKES, "Income"), "The income tax effect on the loss was 311 in 2024."),
        ("Outlook\n" + RETAIL, RETAIL, "Consumer Services' EBITDA was HUF 324.2 billion in 2025."),
        (
            SEGMENTS,
            WASTE,
            "Circular Economy Services lost HUF 29.0 billion (USD 85 million) in 2025,"
            " and HUF 33.4 billion (USD 88 million) in 2024.",
        ),
        (MORE, said(MORE, "bonds"), "The bonds stood at HUF 488,890 million at the end of 2025."),
        (MORE, said(MORE, "range"), "The rates are at least 5.1%."),
        (MORE, said(MORE, "abolished"), "MOL no longer pays the tax, which was abolished."),
        (MORE, said(MORE, "grants"), "MOL recognises grants as deferred income."),
        (MORE, said(MORE, "17%"), "MOL's EBITDA fell by 17% in 2025."),
        (MORE, said(MORE, "Joint"), "Joint control exists because activities require consent."),
    ],
)
def test_right_sentence_is_not_stopped(text: str, quote: str, sentence: str) -> None:
    assert problem(finding(text, quote, sentence)) is None


@pytest.mark.req("GR-4", "GR-5", "WW-3")
@pytest.mark.parametrize(
    ("text", "quote", "sentence", "reason"),
    [
        # another year
        (BALANCE, CASH, "MOL held HUF 297.5 billion of cash in 2025.", "is the number of 2024"),
        (TEXT, said(TEXT, "Imports"), "Imports covered 25.4% in 2025.", "not the number of 2025"),
        # the sign
        (SEGMENTS, WASTE, "Circular Economy Services earned HUF 29.0 billion.", "is negative"),
        (BALANCE, row(BALANCE, "Retail"), "Retail made HUF 37.5 billion in 2024.", "negative"),
        (TEXT, said(TEXT, "negative"), "The segment had an EBITDA of HUF 20.3 bn.", "negative"),
        # the unit or the scale
        (SEGMENTS, RETAIL, "Consumer Services' EBITDA was USD 324.2 million.", "not in USD"),
        (BALANCE, CASH, "MOL's cash was HUF 271,030 billion in 2025.", "scale"),
        (BALANCE, CASH, "MOL's cash was EUR 271,030 million in 2025.", "does not say EUR"),
        (PRODUCTION, row(PRODUCTION, "Diesel"), "MOL sold 11,617 tonnes of diesel.", "tonnes"),
        (TEXT, said(TEXT, "heat"), "Sales of heat were 3,950 GWh.", "GWh"),
        # another table, or below another heading
        (SEGMENTS, CAPEX, "Upstream's EBITDA was HUF 144.9 billion.", "the row belongs to"),
        (PRODUCTION, row(PRODUCTION, "Croatia", 1), "Croatia produced 11.3 of crude oil.", "head"),
        (RISK, row(RISK, "Past"), "MOL's past due claims were 87,989.", "which column"),
        # the direction
        (SEGMENTS, UPSTREAM, "Upstream's EBITDA rose by 15%.", "opposite"),
        (PRODUCTION, row(PRODUCTION, "Hungary"), "Output in Hungary fell to 11.5.", "other way"),
        (TEXT, said(TEXT, "Electr"), "Electricity costs rose by HUF 84.6 billion.", "opposite"),
        # the size of a change for an amount, and an amount for the size of a change
        (TEXT, said(TEXT, "Electr"), "Gas costs fell to HUF 607.0 billion.", "size of a change"),
        (TEXT, said(TEXT, "Equity"), "MOL's equity rose to HUF 232.6 billion.", "size of a change"),
        (BALANCE, CASH, "MOL's cash fell by HUF 271.0 billion in 2025.", "not the size"),
        # two numbers exchanged
        (
            TEXT,
            said(TEXT, "Hungary"),
            "HUF 64,552 million relates to Hungary and HUF 102,638 million to Croatia.",
            "something else",
        ),
        (
            PRODUCTION,
            "Crude oil 35.1 34.0\nNatural gas 37.0 37.7",
            "MOL produced 37.0 of crude oil and 35.1 of natural gas in 2025.",
            "is not the number of",
        ),
        # a segment for the group
        (SEGMENTS, RETAIL, "MOL's EBITDA was HUF 324.2 billion in 2025.", "Consumer Services"),
        # a cause
        (BALANCE, CASH, "MOL's cash fell in 2025 due to higher dividends.", "gives a cause"),
        (TEXT, said(TEXT, "System"), "System expenses fell because of lower prices.", "a cause"),
        (TEXT, said(TEXT, "Electr"), "Gas costs dropped due to the lower prices.", "connects"),
        # a calculation in words
        (BALANCE, CASH, "Cash was HUF 271,030 million plus what was spent.", "calculation"),
        (TEXT, said(TEXT, "Equity"), "Equity doubled to HUF 2,169.4 billion.", "calculation"),
        (BALANCE, CASH, "MOL's cash fell by HUF 27,471 million.", "not in the quote"),
        # a limit
        (TEXT, said(TEXT, "The ratio"), "The ratio has to be above 0.9.", "other direction"),
        (TEXT, said(TEXT, "Impairment"), "Impairment is at least 100%.", "limit"),
        (TEXT, said(TEXT, "Committee"), "The Committee meets at most twice a year.", "limit"),
        # a negation, although the quote has another one
        (TEXT, said(TEXT, "standards"), "The standards are expected to have an impact.", "not"),
        (
            TEXT,
            said(TEXT, "standards"),
            "The standards are expected to have an impact, and were not adopted.",
            "negated",
        ),
        # an addition
        (TEXT, said(TEXT, "Meroco"), "MOL owns 25% of Meroco, the largest producer.", "largest"),
        (
            TEXT,
            said(TEXT, "Meroco"),
            "MOL owns 25% of Meroco, in line with its ambitious target.",
            "is not in the quote",
        ),
        (TEXT, said(TEXT, "Meroco"), "MOL owns 25% of Meroco in Croatia.", "another country"),
        # as in the sentences that were held out
        (COSTS, row(COSTS, "Staff"), "MVM spent HUF 28,409 million on staff.", "is a change"),
        (COSTS, row(COSTS, "Cur"), "Current provisions fell to HUF 4,108 million.", "is a change"),
        (COSTS, row(COSTS, "Cur"), "Non-current provisions were HUF 51,555 million.", "is about"),
        (COSTS, row(COSTS, "Non"), "Current provisions were HUF 61,555 million.", "is about"),
        (COSTS, row(COSTS, "Staff"), "Staff costs were HUF 335,856 in 2025.", "scale"),
        (MOVES, row(MOVES, "Dep"), "The depreciation was 38 in 2025.", "is the number of 2024"),
        (STAKES, row(STAKES, "Duna"), "Duna Zrt. was worth 6,360 in 2024.", "which column"),
        (
            STAKES,
            "Hungarian retail network 7,972 7,972\nSlovak retail network 8,076 8,594",
            "The Hungarian retail network had 8,076, and the Slovak retail network 7,972.",
            "is not the number of",
        ),
        (FINANCE, row(FINANCE, "Total", 1), "Total interest paid was 361,931.", "not in the quote"),
        (FINANCE, row(FINANCE, "Total"), "The interest paid was 361,931 in total.", "total of"),
        (MORE, said(MORE, "hedge"), "The hedge had a value of HUF 62,811 million.", "negative"),
        (
            MORE,
            said(MORE, "bonds"),
            "The bonds were HUF 585,126 million in 2025.",
            "number of 2025",
        ),
        (MORE, said(MORE, "range"), "The rates are no lower than 22.5%.", "other direction"),
        (MORE, said(MORE, "range"), "The rates do not exceed 5.1%.", "other direction"),
        (MORE, said(MORE, "nearly"), "It supplies more than 1.7 million customers.", "direction"),
        (MORE, said(MORE, "up to"), "Costs are 35% lower.", "'up to' is missing"),
        (MORE, said(MORE, "Chinese"), "European makers exported 7.1 million cars.", "country"),
        (MORE, said(MORE, "settle"), "MOL settles its liability in September.", "September"),
        (MORE, said(MORE, "Other"), "MOL received HUF 29.8 billion as compensation.", "a change"),
    ],
)
def test_planted_error_is_caught(text: str, quote: str, sentence: str, reason: str) -> None:
    assert reason in str(problem(finding(text, quote, sentence)))


@pytest.mark.req("GR-4")
def test_profit_of_a_subsidiary_is_not_that_of_the_group() -> None:
    text = "INA Group\n2025 2024\nProfit for the year 62,446 62,104"
    quote = "Profit for the year 62,446 62,104"
    section = "12. Material non-controlling interest"
    wrong = finding(text, quote, "MOL's profit for the year was 62,446 in 2025.", section)
    right = finding(text, quote, "INA's profit for the year was 62,446 in 2025.", section)
    assert "not about the group" in str(problem(wrong))
    assert problem(right) is None


@pytest.mark.req("GR-5")
def test_row_that_is_shown_instead_can_be_read() -> None:
    """A row of numbers says nothing without the years above it."""
    text = shown(finding(BALANCE, CASH, "MOL held HUF 297.5 billion in 2025.")).sentence
    assert text == (
        '"1.3. Assets | HUF million | 31.12.2025 31.12.2024 Change Change % |'
        ' Cash and cash equivalents 271,030 297,501 -26,471 -9"'
    )


@pytest.mark.req("GR-4")
def test_ebitda_of_a_division_is_not_that_of_the_group() -> None:
    text = "2025 2024 Change Change %\nEBITDA 104,404 143,397 -38,993 -27"
    section, quote = "2.5. International business division", "EBITDA 104,404 143,397 -38,993 -27"
    wrong = finding(text, quote, "MVM's EBITDA was 104,404 in 2025.", section, "MVM")
    right = finding(text, quote, "The International EBITDA was 104,404 in 2025.", section, "MVM")
    assert "International" in str(problem(wrong))
    assert problem(right) is None
