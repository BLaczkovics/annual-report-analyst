"""The ratios the app can calculate, and the lines each one needs."""

from dataclasses import dataclass
from typing import Literal

from analyst.types import Item

Ratio = Literal[
    "operating_margin",
    "net_margin",
    "current_ratio",
    "liabilities_to_equity",
    "return_on_equity",
    "cash_flow_to_profit",
    "effective_tax_rate",
    "ebitda",
    "ebitda_margin",
    "net_debt",
    "net_debt_to_ebitda",
    "ebitda_to_interest_paid",
    "free_cash_flow",
]


@dataclass(frozen=True)
class Definition:
    meaning: str  # shown to the model that plans
    inputs: tuple[Item, ...]


_EBITDA: tuple[Item, ...] = ("operating_profit", "depreciation")
_NET_DEBT: tuple[Item, ...] = ("long_term_debt", "short_term_debt", "cash")

RATIOS: dict[Ratio, Definition] = {
    "operating_margin": Definition("operating profit / revenue", ("operating_profit", "revenue")),
    "net_margin": Definition("net profit / revenue", ("net_profit", "revenue")),
    "current_ratio": Definition(
        "current assets / current liabilities", ("current_assets", "current_liabilities")
    ),
    "liabilities_to_equity": Definition(
        "total liabilities / equity", ("total_liabilities", "equity")
    ),
    "return_on_equity": Definition("net profit / equity at year end", ("net_profit", "equity")),
    "cash_flow_to_profit": Definition(
        "operating cash flow / operating profit", ("operating_cash_flow", "operating_profit")
    ),
    "effective_tax_rate": Definition(
        "income tax / profit before tax", ("income_tax", "profit_before_tax")
    ),
    "ebitda": Definition("operating profit + depreciation", _EBITDA),
    "ebitda_margin": Definition("EBITDA / revenue", (*_EBITDA, "revenue")),
    "net_debt": Definition("long-term and short-term debt - cash", _NET_DEBT),
    "net_debt_to_ebitda": Definition("leverage, net debt / EBITDA", (*_NET_DEBT, *_EBITDA)),
    "ebitda_to_interest_paid": Definition(
        "interest cover, EBITDA / interest paid", (*_EBITDA, "interest_paid")
    ),
    "free_cash_flow": Definition(
        "operating cash flow - capital expenditure",
        ("operating_cash_flow", "capital_expenditure"),
    ),
}
