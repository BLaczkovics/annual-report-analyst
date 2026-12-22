"""A right figure from the right passage, given for the wrong thing."""

import pytest

from analyst.verify import problem
from tests.unit.test_support import finding

FLOW = """The net balance of operating cash flow amounted to HUF 501.1 billion, which is HUF 737.4 billion down on the same
period in the previous year. The main reasons behind include:
• Operating profit decreased cash by HUF 294.3 billion.
• Changes in working capital reduced operating cash flows by HUF 550.8 billion:
o the effect of changes in inventories is - HUF 184.6 billion, largely in relation to purchase of natural gas
inventories, due to the base effect of higher energy prices in the previous year;
o changes in derivative financial receivables and liabilities amount to + HUF 132,7 billion.
Investment cash flow reduced cash and cash equivalents by HUF 360.5 billion. This means HUF 219,0 billion lower
cash outflow than the same period in the previous year."""  # noqa: E501
WHOLESALE = """Indicators
EBITDA from wholesale activities was HUF 202.7 billion lower than in the previous period.
Electric energy wholesale
Sales revenue from electricity trading decreased by HUF 296.3 billion, with sales to universal service providers coming
in HUF 6.6 billion higher. Revenue from energy regulation and from other items rose by HUF 7.4 billion."""  # noqa: E501
HEAT = """Flexible electricity generation and heat generation
The amount of EBITDA from flexible electricity generation and heat generation is HUF 5.2 billion down on the prior-
period figure.
Revenue from sale of heat decreased by HUF 4.1 billion due to lower unit prices, with an increase in volumes sold."""  # noqa: E501
GRID = """Electric energy transmission
The EBITDA of the electric energy transmission activity decreased by HUF 14.7 billion. Tariff revenues fell by
HUF 90.7 billion mainly as a result of lower system operator tariff.
Natural gas storage level (%) 48 60 -12 -20"""  # noqa: E501
CASH_FLOW = "1.2. Cash flow"
NETWORKS = "2.2. Infrastructure business division"
TRADING = "2.3. Wholesale division > Indicators"
GENERATION = (
    "2.1. Power generation business division > Flexible electricity generation and heat generation"
)
CAPITAL = "• Changes in working capital reduced operating cash flows by HUF 550.8 billion:"
DERIVATIVES = (
    "o changes in derivative financial receivables and liabilities amount to + HUF 132,7 billion."
)
SALES = WHOLESALE[WHOLESALE.index("Sales revenue") : WHOLESALE.index(" Revenue from energy")]
EBITDA = HEAT[HEAT.index("The amount") : HEAT.index("\nRevenue")]


@pytest.mark.req("GR-4", "WW-3")
@pytest.mark.parametrize(
    ("text", "section", "quote", "sentence", "reason"),
    [
        (
            FLOW, CASH_FLOW, CAPITAL,
            "MVM's working capital changes reduced operating cash flows by HUF 550.8 billion in"
            " 2025.",
            "against the year before",
        ),
        (
            FLOW, CASH_FLOW, DERIVATIVES,
            "MVM's changes in derivative financial receivables and liabilities increased operating"
            " cash flows by HUF 132.7 billion in 2025.",
            "against the year before",
        ),
        (
            WHOLESALE, TRADING, SALES,
            "MVM's universal service provider sales, which are regulated, increased by HUF 6.6"
            " billion in 2025.",
            "this is about Wholesale",
        ),
        (
            HEAT, GENERATION, EBITDA,
            "MVM's Power generation segment experienced a decrease in EBITDA of HUF 5.2 billion"
            " compared to the prior period.",
            "this is about Flexible electricity generation and heat generation",
        ),
        (
            WHOLESALE, "2.4. Retail and customer relations business division > Indicators", SALES,
            "MVM's sales to universal service providers rose by HUF 6.6 billion in 2025.",
            "this is about Retail and customer relations",
        ),
    ],
)  # fmt: skip
def test_figure_of_something_else_is_stopped(
    text: str, section: str, quote: str, sentence: str, reason: str
) -> None:
    assert reason in str(problem(finding(text, quote, sentence, section, "MVM")))


@pytest.mark.req("GR-4", "WW-3")
@pytest.mark.parametrize(
    ("text", "section", "quote", "sentence"),
    [
        (
            FLOW, CASH_FLOW, CAPITAL,
            "Changes in working capital reduced MVM's operating cash flow by HUF 550.8 billion"
            " compared with 2024.",
        ),
        (
            FLOW, CASH_FLOW, FLOW[FLOW.index("Investment") : FLOW.index(" This means")],
            "Investment cash flow reduced MVM's cash by HUF 360.5 billion in 2025.",
        ),
        (
            WHOLESALE, TRADING, SALES,
            "In MVM's wholesale division, sales to universal service providers were HUF 6.6"
            " billion higher in 2025.",
        ),
        (
            HEAT, GENERATION, EBITDA,
            "The EBITDA of MVM's flexible electricity and heat generation fell by HUF 5.2 billion"
            " in 2025.",
        ),
        (
            HEAT, GENERATION, HEAT[HEAT.index("Revenue from") :],
            "MVM's power generation division earned HUF 4.1 billion less from the sale of heat in"
            " 2025 due to lower unit prices.",
        ),
        (
            GRID, NETWORKS, GRID[GRID.index("The EBITDA") : GRID.index(" Tariff")],
            "MVM's electricity transmission EBITDA decreased by HUF 14.7 billion in 2025.",
        ),
        (
            GRID, NETWORKS, GRID.splitlines()[-1],
            "MVM's natural gas storage level was 48% in 2025, 12 percentage points lower than a"
            " year before.",
        ),
    ],
)  # fmt: skip
def test_figure_that_is_named_rightly_passes(
    text: str, section: str, quote: str, sentence: str
) -> None:
    assert problem(finding(text, quote, sentence, section, "MVM")) is None


UNITS = """Total investments in the Downstream business unit reached HUF 316 billion, representing a 45% increase compared to 2023.
In 2025, Upstream continued to be a key cash flow contributor of the MOL Group, with HUF 288.9bn (USD 792mn) simplified free cash flow generated.
Upstream and Downstream together invested HUF 400 billion."""  # noqa: E501
RENT = (
    "In the period concerned HUF 177 million income from rental and HUF 229 million direct"
    " operating expenses arose in relation to the investment properties of the Group."
)
FEES = (
    "The amount recognised in profit or loss for 2025 for investment property is HUF 1,349 million"
    " operating expense and HUF 3,582 million rental income."
)


@pytest.mark.req("GR-4", "WW-3")
@pytest.mark.parametrize(
    ("text", "quote", "sentence", "reason"),
    [
        (UNITS, UNITS.splitlines()[0],
         "The MOL Group's total investments reached HUF 316 billion.", "this is about Downstream"),
        (UNITS, UNITS.splitlines()[1],
         "The MOL Group generated simplified free cash flow of HUF 288.9 billion in 2025.",
         "this is about Upstream"),
        (RENT, RENT, "MVM earned HUF 229 million in rental income from its investment properties.",
         "is said of something else"),
        (FEES, FEES, "MOL earned rental income of HUF 1,349 million from its investment property.",
         "is said of something else"),
    ],
)  # fmt: skip
def test_figure_of_the_neighbour_is_stopped(
    text: str, quote: str, sentence: str, reason: str
) -> None:
    assert reason in str(problem(finding(text, quote, sentence)))


@pytest.mark.req("GR-4", "WW-3")
@pytest.mark.parametrize(
    ("text", "quote", "sentence"),
    [
        (UNITS, UNITS.splitlines()[0], "MOL's Downstream unit invested HUF 316 billion in all."),
        (UNITS, UNITS.splitlines()[2], "MOL's Upstream and Downstream invested HUF 400 billion."),
        (RENT, RENT, "MVM earned HUF 177 million in rental income from its investment properties."),
        (RENT, RENT, "Direct operating expenses of MVM's investment properties were HUF 229"
         " million."),
        (FEES, FEES, "MOL's investment property brought HUF 3,582 million of rental income."),
        (
            UNITS, UNITS.splitlines()[1],
            "MOL's exploration and production generated HUF 288.9 billion of simplified free cash"
            " flow.",
        ),
    ],
)  # fmt: skip
def test_figure_with_its_own_name_passes(text: str, quote: str, sentence: str) -> None:
    assert problem(finding(text, quote, sentence)) is None
