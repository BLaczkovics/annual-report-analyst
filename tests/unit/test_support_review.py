"""What the review of the verifier found: tables, running text, and quotes that are put together."""

import pytest

from analyst.compose import shown
from analyst.quotes import is_quoted
from analyst.verify import problem
from tests.unit.test_support import SEGMENTS, finding, row

LAST_YEAR = """Upstream Downstream Other Total 2024
Total revenue 700 200 90 990"""

LAND = """Land Plant Other Total
At 1 Jan 2024
Gross value 100 200 50 350
Depreciation for the year (6) (16) (16) (38)
At 31 Dec 2024
Closing net book value 94 184 34 312
Depreciation for the year (7) (17) (17) (41)
At 31 Dec 2025
Of which: current 5 6 7 18"""

INCOME = """1.1. Income Statement
HUF million
FY 2025 FY 2024 Change Change %
EBITDA 825,404 910,481 -85,077 -9
OPERATING PROFIT 557,359 644,555 -87,196 -14
Net finance costs -79,291 -102,800 +23,509 +23
Profit of associates 13,517 3,817 +9,700 +254
Profit before tax 491,585 545,572 -53,987 -10
Net cash flows from operating activities 501,051 1,238,499 -737,448 -60
Net cash flows from investing activities -401,051 -238,499 -162,552 +68
Payments in the current period -5,993 -5,095 -898 +18
Staff costs 335,856 307,447 +28,409 +9
Sales 701,962 653,289 +48,673 +7
Impairment recognised in the reporting year - -
Acquisition of subsidiaries, net of cash received -360,894 -45,233 -315,661 +698
Write-down recognised in profit or loss 120 80 +40 +50"""

KEY = """HUF billion
Basic EPS, HUF 496.2 715.4 (31)
Net gearing 14.9% 14.0% n.a.
Stake 95% 95%
Total - FY 2024 29.6 33.0 1.5 2.3 45.3 3.9 115.8
Net Debt/EBITDA 0.74 0.59 n.a.
Natural gas price sensitivity
-10% case 341"""

SHOPS = """Retail sales of refined products (kt) 2025 2024 YoY %
Hungary 1,358 1,395 (3)
Shops 1,409 1,329 6
3m BUBOR (%) 6.5 7.3 (11)
Gearing ratio (%) 14.9% 14.0% 6
Gas price (EUR/MWh) 35.4 34.6 2"""

TWO = row(SEGMENTS, "Consumer")

TEXT = (
    "Gas costs rose by HUF 1.7 billion, maintenance costs by HUF 0.6 billion, and staff costs by"
    " HUF 1.9 billion. The excise duty was HUF 1,933,997 million in 2025 and HUF 1,778,682 million"
    " in 2024. The segment had an EBITDA of HUF -11.3 bn. Net debt increased from HUF 811 bn to"
    " HUF 905 bn in 2025. Production averaged 93.1 mboepd, which is 1.2 mboepd more than in 2024."
    " MVM MIFU Kft. had revenues of HUF 3 billion from heat. EBITDA fell by 17% in 2025."
    " Crude processing reached 13.4 million tons. In 2024 HUF 43,177 million was used up."
    " The limit amounted to EUR 5,000,000. Outlook for 2026."
    " Brent averaged 69.1 USD/bbl (down from 80.8 USD/bbl in 2024)."
    " After growth of 2.8% in 2024, the US economy expanded by 2.1% in 2025."
    " IFRS 18 is effective for years beginning on or after 1 January 2027."
)


def said(part: str) -> str:
    return next(one.strip(" .") + "." for one in TEXT.split(". ") if part in one)


@pytest.mark.req("GR-4", "WW-3")
@pytest.mark.parametrize(
    ("text", "quote", "sentence"),
    [
        (LAST_YEAR, row(LAST_YEAR, "Total"), "MOL's total revenue was 990 in 2024."),
        (LAND, row(LAND, "Dep"), "The depreciation was 38 in 2024."),
        (LAND, row(LAND, "Dep", 1), "The depreciation was 41 in 2025."),
        (LAND, row(LAND, "Closing"), "The closing net book value was 312 at the end of 2024."),
        (LAND, row(LAND, "Of which"), "The current part was 18 at the end of 2025."),
        (INCOME, row(INCOME, "Pay"), "MVM paid out HUF 5,993 million in 2025."),
        (INCOME, row(INCOME, "Net fin"), "Net finance costs improved by HUF 23,509 million."),
        (INCOME, row(INCOME, "Sales"), "MVM's sales grew by about 7% in 2025."),
        (INCOME, row(INCOME, "EBITDA"), "EBITDA was lower in 2025 than in 2024."),
        (INCOME, row(INCOME, "EBITDA"), "EBITDA fell by 9% compared with 2024."),
        (SHOPS, row(SHOPS, "Gear"), "The gearing ratio rose from 14.0% to 14.9%."),
        (SHOPS, row(SHOPS, "Gas"), "The gas price was EUR 35.4/MWh in 2025."),
        (SEGMENTS, TWO, "Consumer Services' EBITDA rose by 25% to USD 927 million in 2025."),
        (TEXT, said("Gas"), "Staff costs rose by HUF 1.9 billion."),
        (TEXT, said("excise"), "Duty rose from HUF 1,778,682 million to HUF 1,933,997 million."),
        (TEXT, said("-11.3"), "The segment had an EBITDA loss of HUF 11.3 billion."),
        (TEXT, said("Net debt"), "Net debt was HUF 905 billion in 2025."),
        (TEXT, said("mboepd"), "Production rose by 1.2 mboepd in 2025."),
        (TEXT, said("limit"), "The limit was EUR 5 million."),
        # what the second set of sentences showed
        (INCOME, row(INCOME, "Sales"), "Sales grew by HUF 48,673 million between 2024 and 2025."),
        (
            INCOME,
            row(INCOME, "Sales"),
            "Sales were HUF 701,962 million in 2025, compared to HUF"
            " 653,289 million in 2024, an increase of HUF 48,673 million or 7%.",
        ),
        (INCOME, row(INCOME, "Acq"), "MVM spent HUF 360,894 million on buying subsidiaries."),
        (INCOME, row(INCOME, "Write"), "MVM wrote down plant and equipment by HUF 120 million."),
        (KEY, row(KEY, "Net gear"), "MOL's net gearing rose from 14.0% in 2024 to 14.9% in 2025."),
        (KEY, row(KEY, "Total"), "MOL spent HUF 115.8 billion on capex in 2024."),
        (KEY, row(KEY, "Stake"), "MOL owns 95% of the stake."),
        (KEY, row(KEY, "-10%"), "If prices fall by 10%, the value rises by 341."),
        (TEXT, said("Brent"), "Brent averaged 69.1 USD/bbl in 2025, after 80.8 USD/bbl in 2024."),
        (TEXT, said("US ec"), "US growth slowed from 2.8% in 2024 to 2.1% in 2025."),
        (TEXT, said("IFRS 18"), "IFRS 18 is not yet effective."),
    ],
)
def test_right_sentence_is_not_stopped(text: str, quote: str, sentence: str) -> None:
    assert problem(finding(text, quote, sentence)) is None


@pytest.mark.req("GR-4", "GR-5", "WW-3")
@pytest.mark.parametrize(
    ("text", "quote", "sentence", "reason"),
    [
        (LAST_YEAR, row(LAST_YEAR, "Total"), "Total revenue was 990 in 2025.", "of 2024"),
        (LAND, row(LAND, "Dep"), "The depreciation was 38 in 2025.", "of 2024"),
        # the name of the row
        (INCOME, row(INCOME, "Profit of"), "MVM's profit was HUF 13,517 million.", "is about"),
        (INCOME, row(INCOME, "OPER"), "Profit before tax was HUF 557,359 million.", "is about"),
        (INCOME, row(INCOME, "OPER"), "Operating costs were HUF 557,359 million.", "is about"),
        (INCOME, row(INCOME, "Net cash"), "Investing cash flow was HUF 501,051 million.", "about"),
        # negations and "unchanged"
        (INCOME, row(INCOME, "EBITDA"), "MVM's EBITDA did not fall in 2025.", "not"),
        (INCOME, row(INCOME, "EBITDA"), "MVM's EBITDA was stable in 2025.", "stable"),
        (INCOME, row(INCOME, "Staff"), "MVM had no staff costs in 2025.", "no"),
        (INCOME, row(INCOME, "Imp"), "MVM recognised impairment in 2025.", "no number"),
        # the year of a change
        (INCOME, row(INCOME, "OPER"), "Operating profit fell by 14% in 2024.", "of 2025"),
        (INCOME, row(INCOME, "OPER"), "MVM's operating profit fell in 2024.", "of 2025"),
        (TEXT, said("17%"), "EBITDA fell by 17% in 2026.", "2026"),
        (TEXT, said("used up"), "In 2025 HUF 43.2 billion was used up.", "2025"),
        # better and worse
        (INCOME, row(INCOME, "Net fin"), "Net finance costs worsened in 2025.", "other way"),
        (INCOME, row(INCOME, "Sales"), "Sales grew by 7% in 2024 compared with 2023.", "2023"),
        (TEXT, said("US ec"), "US growth slowed from 2.1% in 2024 to 2.8% in 2025.", "not the num"),
        # units of the row
        (SHOPS, row(SHOPS, "Hun"), "Sales in Hungary were HUF 1,358 billion.", "HUF"),
        (SHOPS, row(SHOPS, "Hun"), "Sales in Hungary fell by 3 kt.", "percentage"),
        (SHOPS, row(SHOPS, "Shops"), "The number of shops rose by 6.", "percentage"),
        (SHOPS, row(SHOPS, "Gas"), "The gas price was USD 35.4/MWh.", "USD"),
        (SHOPS, row(SHOPS, "3m"), "The 3-month BUBOR rose to 6.5%.", "other way"),
        # HUF and USD side by side
        (SEGMENTS, TWO, "Consumer Services' EBITDA rose by 25% to HUF 324.2 billion.", "25"),
        # several rows
        (
            INCOME,
            f"{row(INCOME, 'EBITDA')}\n{row(INCOME, 'OPER')}",
            "MVM's EBITDA and operating profit rose in 2025.",
            "other way",
        ),
        # running text
        (TEXT, said("Gas"), "Gas costs rose by HUF 1.9 billion.", "something else"),
        (TEXT, said("Gas"), "Staff costs rose by HUF 0.6 billion.", "something else"),
        (TEXT, said("excise"), "Excise duty fell to HUF 1,933,997 million.", "other way"),
        (
            TEXT,
            said("excise"),
            "Duty fell from HUF 1,933,997 million to HUF 1,778,682 million.",
            "other way",
        ),
        (TEXT, said("Net debt"), "Net debt was HUF 811 billion in 2025.", "not the number of"),
        (TEXT, said("-11.3"), "The segment had an EBITDA of HUF 11.3 billion.", "negative"),
        (
            TEXT,
            "MVM MIFU Kft. had revenues of HUF 3 billion from heat.",
            "MVM's revenues from heat were HUF 3 billion.",
            "MIFU",
        ),
        (TEXT, said("Crude"), "MOL processed 13.4 million barrels of crude.", "barrels"),
        (TEXT, said("Crude"), "MOL processed 13.4 billion tons of crude.", "billion"),
    ],
)
def test_planted_error_is_caught(text: str, quote: str, sentence: str, reason: str) -> None:
    assert reason in str(problem(finding(text, quote, sentence)))


@pytest.mark.req("GR-4", "WW-3")
@pytest.mark.parametrize(
    "quote",
    [
        "EBITDA\n644,555",  # the name of one row and a number of another
        "OPERATING PROFIT\n825,404 910,481 -85,077 -9",
        "Profit before tax 491,585 545,572 -53,987 -10\nEBITDA 825,404 910,481 -85,077 -9",
        "EBITDA 825 404 910 481 -85,077 -9",  # other numbers, if spaces do not count
    ],
)
def test_lines_that_are_put_together_are_no_quote(quote: str) -> None:
    assert not is_quoted(finding(INCOME, quote, "x"))


@pytest.mark.req("GR-4")
def test_word_left_out_at_a_line_break_is_noticed() -> None:
    text = "MOL's exposure to Ukraine is not significant apart of the crude flow."
    quote = "MOL's exposure to Ukraine is\nsignificant apart of the crude flow."
    assert not is_quoted(finding(text, quote, "x"))


@pytest.mark.req("GR-5")
@pytest.mark.parametrize(
    ("text", "quote", "above"),
    [
        (INCOME, row(INCOME, "EBITDA"), "FY 2025 FY 2024 Change Change % | EBITDA 825,404"),
        (LAND, row(LAND, "Closing"), '"Closing net book value'),  # not "At 1 Jan 2024"
        (
            "engineering for these activities.\n31 Dec 2025 31 Dec 2024\nOther 894 1,395",
            "Other 894 1,395",
            '"31 Dec 2025 31 Dec 2024 | Other',
        ),
        (
            "HRK bond HRK 2,000 million due 2026 78 72\nNet Debt 812 681",
            "Net Debt 812 681",
            '"Net Debt',
        ),
        (SEGMENTS, TWO, "HUF billion USD million | FY 2025"),
    ],
)
def test_only_the_header_of_a_row_is_shown_with_it(text: str, quote: str, above: str) -> None:
    assert above in shown(finding(text, quote, "x")).sentence
