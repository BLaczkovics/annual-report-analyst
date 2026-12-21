"""The ratios the app can calculate: what they mean, and how each one is worked out."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import Literal, get_args

from analyst.types import PAYMENTS, Fact, Item, Sign, Unit

Ratio = Literal[
    "operating_margin",
    "net_margin",
    "current_ratio",
    "quick_ratio",
    "debt_to_equity",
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
    "total_debt",
    "equity_ratio",
    "working_capital",
    "net_finance_result",
]


# Some companies print these as negative numbers. A formula needs the amount.
_AMOUNTS: frozenset[Item] = PAYMENTS | {"depreciation", "finance_costs"}


@dataclass(frozen=True)
class Definition:
    """The sum of some lines, for most ratios divided by the sum of others."""

    meaning: str  # shown to the model that plans
    unit: Unit
    plus: tuple[Item, ...]
    minus: tuple[Item, ...] = ()
    divided_by: tuple[Item, ...] = ()
    above_zero: tuple[Item, ...] = ()  # beside the divisor: without it, the ratio means nothing

    @property
    def inputs(self) -> tuple[Item, ...]:
        return self.plus + self.minus + self.divided_by

    @property
    def formula(self) -> str:
        """The definition in full, because companies define some of these ratios differently."""
        top = " - ".join([" + ".join(map(words, self.plus)), *map(words, self.minus)])
        if not self.divided_by:
            return top
        bottom = " + ".join(map(words, self.divided_by))
        parts = [f"({part})" if {"+", "-"} & {*part.split()} else part for part in (top, bottom)]
        return " / ".join(parts)

    def spreadsheet(self, cells: Mapping[Item, str]) -> str:
        """The same calculation with the cells of a spreadsheet."""

        def total(items: tuple[Item, ...], sign: str) -> str:
            return sign.join(f"ABS({cells[i]})" if i in _AMOUNTS else cells[i] for i in items)

        top = "-".join([total(self.plus, "+"), *([total(self.minus, "-")] if self.minus else [])])
        return f"({top})/({total(self.divided_by, '+')})" if self.divided_by else top

    def calculate(self, values: Mapping[Item, Decimal]) -> Decimal:
        """Raises ValueError if the result would mean nothing."""

        def total(items: tuple[Item, ...]) -> Decimal:
            return sum((amount(item, values[item]) for item in items), Decimal(0))

        for item in self.above_zero:
            if values[item] <= 0:
                raise ValueError(f"{words(item)} is not above zero")
        top = total(self.plus) - total(self.minus)
        if not self.divided_by:
            return top
        if (bottom := total(self.divided_by)) <= 0:
            raise ValueError(f"{' + '.join(map(words, self.divided_by))} is not above zero")
        return top / bottom


def amount(item: Item, value: Decimal) -> Decimal:
    """The value as a formula needs it."""
    return abs(value) if item in _AMOUNTS else value


_FLOWS: tuple[Item, ...] = ("investing_cash_flow", "financing_cash_flow")


def counted(facts: Sequence[Fact], signs: Sequence[Sign]) -> list[Decimal]:
    """The amounts of the lines as a calculation of the user needs them.

    What went into investing is printed as an outflow. As a part of a sum it keeps its sign, but
    "after investing" and "the share that went into investing" mean the amount.
    """
    found = []
    alone = "/" in signs and sum(sign in ("+", "-") for sign in signs) == 1
    for fact, sign in zip(facts, signs, strict=True):
        amounts = fact.item in _FLOWS and fact.value < 0 and (sign == "-" or alone)
        printed_as_loss = fact.item in _AMOUNTS and fact.value < 0
        turned = fact.is_turned or amounts or printed_as_loss
        found.append(-fact.value if turned else fact.value)
    return found


def words(name: str) -> str:
    """A line or a ratio as the app writes it. A printed label stays as it is."""
    if name not in _NAMES:
        return name
    return name.replace("_", " ").replace("ebitda", "EBITDA")


_NAMES = frozenset({*get_args(Item), *get_args(Ratio)})
_DEBT: tuple[Item, ...] = ("long_term_debt", "short_term_debt")
_EBITDA: tuple[Item, ...] = ("operating_profit", "depreciation")

RATIOS: dict[Ratio, Definition] = {
    "operating_margin": Definition(
        "operating profit / revenue", "percent", ("operating_profit",), divided_by=("revenue",)
    ),
    "net_margin": Definition(
        "net profit / revenue", "percent", ("net_profit",), divided_by=("revenue",)
    ),
    "current_ratio": Definition(
        "current assets / current liabilities",
        "times",
        ("current_assets",),
        divided_by=("current_liabilities",),
    ),
    "quick_ratio": Definition(
        "current assets without inventories / current liabilities",
        "times",
        ("current_assets",),
        ("inventories",),
        ("current_liabilities",),
    ),
    "debt_to_equity": Definition("financial debt / equity", "times", _DEBT, divided_by=("equity",)),
    "liabilities_to_equity": Definition(
        "total liabilities / equity", "times", ("total_liabilities",), divided_by=("equity",)
    ),
    "return_on_equity": Definition(
        "net profit / equity at year end", "percent", ("net_profit",), divided_by=("equity",)
    ),
    "cash_flow_to_profit": Definition(
        "operating cash flow / operating profit",
        "times",
        ("operating_cash_flow",),
        divided_by=("operating_profit",),
    ),
    "effective_tax_rate": Definition(
        "income tax / profit before tax",
        "percent",
        ("income_tax",),
        divided_by=("profit_before_tax",),
        above_zero=("income_tax",),
    ),
    "ebitda": Definition("operating profit + depreciation", "money", _EBITDA),
    "ebitda_margin": Definition("EBITDA / revenue", "percent", _EBITDA, divided_by=("revenue",)),
    "net_debt": Definition("long-term and short-term debt - cash", "money", _DEBT, ("cash",)),
    "net_debt_to_ebitda": Definition(
        "leverage, net debt / EBITDA", "times", _DEBT, ("cash",), _EBITDA
    ),
    "ebitda_to_interest_paid": Definition(
        "interest cover, EBITDA / interest paid", "times", _EBITDA, divided_by=("interest_paid",)
    ),
    "free_cash_flow": Definition(
        "operating cash flow - capital expenditure",
        "money",
        ("operating_cash_flow",),
        ("capital_expenditure",),
    ),
    "total_debt": Definition("total or gross debt, long-term + short-term debt", "money", _DEBT),
    "equity_ratio": Definition(
        "equity / total assets", "percent", ("equity",), divided_by=("total_assets",)
    ),
    "working_capital": Definition(
        "current assets - current liabilities",
        "money",
        ("current_assets",),
        ("current_liabilities",),
    ),
    "net_finance_result": Definition(
        "finance income - finance costs", "money", ("finance_income",), ("finance_costs",)
    ),
}

# Sums of lines with a name of their own, which can be a part of another calculation
SUMS: tuple[Ratio, ...] = tuple(name for name, one in RATIOS.items() if one.unit == "money")
