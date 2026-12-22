"""The things the parts of the app hand to each other."""

import re
from decimal import ROUND_HALF_UP, Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict

Status = Literal["validated", "unchecked", "restated", "failed"]
Item = Literal[
    "total_assets",
    "non_current_assets",
    "current_assets",
    "property_plant_equipment",
    "inventories",
    "receivables",
    "cash",
    "equity",
    "total_liabilities",
    "non_current_liabilities",
    "current_liabilities",
    "long_term_debt",
    "short_term_debt",
    "payables",
    "revenue",
    "depreciation",
    "operating_profit",
    "finance_income",
    "finance_costs",
    "profit_before_tax",
    "income_tax",
    "net_profit",
    "net_profit_to_owners",
    "earnings_per_share",
    "income_tax_paid",
    "cash_flow_before_working_capital",
    "operating_cash_flow",
    "capital_expenditure",
    "interest_paid",
    "dividends_paid",
    "investing_cash_flow",
    "financing_cash_flow",
]

# Printed as negative numbers. What counts is the amount that was paid.
PAYMENTS: frozenset[Item] = frozenset(
    {"capital_expenditure", "interest_paid", "income_tax_paid", "dividends_paid"}
)

# Lines without a name in the app. A payment is printed as an outflow, both companies print their
# net finance cost as a loss, and an income inside the costs is printed as what it takes off them.
_PAID = re.compile(r"\b(?:paid|payments?|repayments?|acquisition|purchase)\b", re.IGNORECASE)
_NET_COST = re.compile(
    r"\bnet finance (?:costs?|expenses?)|finance expenses?, net\b", re.IGNORECASE
)
_TAKES_OFF = re.compile(r"^(?!.*comprehensive)[^/]*\b(?:income|received|capitalised)\b", re.I)


def is_turned(item: Item | None, label: str, statement: str, value: Decimal) -> bool:
    """Whether the amount that people mean has the opposite sign of the printed value."""
    if item:
        return item in PAYMENTS and value < 0
    if statement == "cash_flow" and _PAID.search(label):
        return True
    return bool(_NET_COST.search(label) or (value < 0 and _TAKES_OFF.search(label)))


SCALE_NAMES = {1: "", 10**3: " thousand", 10**6: " million", 10**9: " billion"}


class SumCheck(BaseModel):
    """A sum of the statement that covers a figure, such as: Total assets = ..."""

    model_config = ConfigDict(frozen=True)

    rule: str
    passed: bool
    between_statements: bool = False  # it compares one line as two statements print it


class Fact(BaseModel):
    """One figure of a report, with the place it was printed."""

    model_config = ConfigDict(frozen=True)

    id: str
    company: str
    report: str  # title of the report
    statement: str
    label: str  # as printed
    item: Item | None
    line: str = ""  # its label, with the place if the company uses the label twice
    year: int
    value: Decimal  # in full units
    printed: str
    currency: str
    scale: int
    page_pdf: int
    page_printed: int
    parser: str
    remark: str | None = None  # what this line has in it that the same line elsewhere may not
    first_printed: str | None = None  # by an earlier report, if the company changed it later
    status: Status
    checks: tuple[SumCheck, ...]  # the sums that cover it
    url: str = ""  # of the report
    box: tuple[float, float, float, float] | None = None  # left, top, right, bottom on the page
    table: tuple[float, float] | None = None  # top and bottom of all figures on the page

    @property
    def unit(self) -> "Unit":
        return "money"

    @property
    def key(self) -> str:
        """What the app looks the line up by."""
        return self.item or self.line or self.label

    @property
    def is_turned(self) -> bool:
        return is_turned(self.item, self.label, self.statement, self.value)

    @property
    def link(self) -> str:
        return f"{self.url}#page={self.page_pdf}"

    @property
    def amount(self) -> str:
        printed = self.printed.rstrip(",.")  # one report has a stray comma
        return f"{self.currency} {printed}{SCALE_NAMES[self.scale]}"


Unit = Literal["percent", "times", "money"]
# Added, taken away, divided by, and taken away from what it is divided by
Sign = Literal["+", "-", "/", "/-"]


class Calculation(BaseModel):
    """A ratio for one year, or a result of any lines, with everything it was worked out from."""

    model_config = ConfigDict(frozen=True)

    label: str
    company: str
    year: int
    value: Decimal  # not rounded
    unit: Unit
    formula: str
    inputs: tuple[Fact, ...]  # of one company all from one report
    signs: tuple[Sign, ...] = ()  # one for each input, if the question named the lines itself
    original: "Calculation | None" = None  # on the first report, if the company changed an input

    @property
    def amount(self) -> str:
        if self.unit == "percent":
            return f"{rounded(self.value * 100, 1)}%"
        if self.unit == "times":
            return rounded(self.value, 2)
        return money(self.value, self.inputs[0])


class Part(BaseModel):
    """A line that moved a result."""

    model_config = ConfigDict(frozen=True)

    old: Fact
    new: Fact
    effect: Decimal  # on the result: a cost that rises has a negative effect


class Change(BaseModel):
    """What happened to a line or a ratio between two years.

    The effects of the parts add up exactly to the change.
    """

    model_config = ConfigDict(frozen=True)

    old: Fact | Calculation
    new: Fact | Calculation
    parts: tuple[Part, ...] = ()  # the largest effect first; empty if no sum explains the line

    @property
    def company(self) -> str:
        return self.new.company

    @property
    def year(self) -> str:
        return f"{self.old.year} to {self.new.year}"

    @property
    def value(self) -> Decimal:
        return self.new.value - self.old.value

    @property
    def unit(self) -> Unit:
        return self.new.unit if isinstance(self.new, Calculation) else "money"

    @property
    def _sizes(self) -> tuple[Decimal, Decimal] | None:
        """Both values as amounts that can grow or shrink, if the line has such a meaning.

        It has none if a loss became a gain, or an expense an income.
        """
        old, new = self.old.value, self.new.value
        if any(isinstance(end, Fact) and end.is_turned for end in (self.old, self.new)):
            return (abs(old), abs(new)) if old * new >= 0 else None
        if self.unit != "money":
            return old, new
        return (old, new) if min(old, new) >= 0 else None

    @property
    def growth(self) -> Decimal:
        """The change of the amount. A payment is printed as (100), and grows by 20 to (120)."""
        return self._sizes[1] - self._sizes[0] if self._sizes else self.value

    @property
    def share(self) -> Decimal | None:
        """The change of an amount as a share of the old value."""
        if self.unit != "money" or self._sizes is None or not self._sizes[0]:
            return None
        return self.growth / self._sizes[0]

    @property
    def direction(self) -> Literal["up", "down"] | None:
        """None if nothing changed, or for a line where "up" could mean both."""
        if not self._sizes or not self.value:
            return None
        return "up" if self.growth > 0 else "down"

    @property
    def label(self) -> str:
        word = {"up": "Increase", "down": "Decrease", None: "Change"}[self.direction]
        return f"{word} in {self.new.label}"

    @property
    def amount(self) -> str:
        if self.unit == "percent":
            return f"{rounded(abs(self.value) * 100, 1)} percentage points"
        if self.unit == "times":
            return rounded(abs(self.value), 2)
        like = self.new.inputs[0] if isinstance(self.new, Calculation) else self.new
        if self._sizes is None:
            return money(self.value, like, "+")
        share = f" ({rounded(abs(self.share) * 100, 1)}%)" if self.share is not None else ""
        return money(abs(self.value), like) + share


Figure = Fact | Calculation | Change  # what a sentence of the answer can refer to


def rounded(value: Decimal, places: int, sign: str = "") -> str:
    """Round half up, as people do. Python's own formatting rounds 0.125 to 0.12."""
    found = value.quantize(Decimal(1).scaleb(-places), ROUND_HALF_UP) + 0  # no "-0.0"
    return f"{found:{sign},}"


def money(value: Decimal, like: Fact, sign: str = "") -> str:
    """Write a value in the unit of a printed figure."""
    places = 0 if like.scale > 1 else 2
    return f"{like.currency} {rounded(value / like.scale, places, sign)}{SCALE_NAMES[like.scale]}"


Grade = Literal["answers", "same subject", "unrelated"]


class Passage(BaseModel):
    """A piece of commentary or of the notes. Figures in it are not checked by any sum."""

    model_config = ConfigDict(frozen=True)

    id: str
    company: str
    report: str  # title of the report
    year: int  # financial year of the report
    kind: Literal["commentary", "notes"]
    section: str  # the headings above it
    text: str
    page_pdf: int
    page_printed: int
    score: float  # cosine similarity with the search, 1 is the same direction
    rerank_score: float | None = None  # how well it fits the query, 0 to 1
    grade: Grade | None = None  # what the language model says about it
    url: str = ""  # of the report

    @property
    def link(self) -> str:
        return f"{self.url}#page={self.page_pdf}"


class SearchResult(BaseModel):
    """What the search module looked for in the reports of one company, and what it found."""

    company: str
    years: tuple[int, ...]  # financial years of the reports
    topic: str
    queries: list[list[str]]  # of each pass
    passages: list[Passage]  # everything that was judged, in that order
    failed: str = ""  # why the search could not be finished

    @property
    def found(self) -> list[Passage]:
        return [passage for passage in self.passages if passage.grade == "answers"]

    def pages(self) -> dict[int, str]:
        """The pages that answer, as "12, 40", for each year that has any."""
        pages: dict[int, list[int]] = {}
        for passage in sorted(self.found, key=lambda p: (p.year, p.page_pdf)):
            pages.setdefault(passage.year, []).append(passage.page_pdf)
        return {year: ", ".join(map(str, dict.fromkeys(found))) for year, found in pages.items()}


class StepResult(BaseModel):
    facts: list[Fact] = []
    calculations: list[Calculation] = []
    changes: list[Change] = []
    search: SearchResult | None = None
    missing: list[str] = []  # what was asked for and is not there
    errors: list[str] = []  # why there is no result, as sentences for the user
    notes: list[str] = []  # what one has to know about the result, as sentences for the user

    @property
    def figures(self) -> list[Figure]:
        return [*self.facts, *self.calculations, *self.changes]


class Choice(BaseModel):
    """Which true statements about the figures answer the question. The model only picks them."""

    quantity: str = ""  # what is asked for, in the words of the question
    other: list[str] = []  # names of figures that are not what is asked for
    statements: list[str] = []


class Finding(BaseModel):
    """What a passage says, with the words of the passage that say it."""

    passage: Passage
    quote: str
    sentence: str


class Reading(BaseModel):
    """What the passages of one search say about its topic."""

    stated: Literal["yes", "partly", "no"]
    not_stated: str  # makes the model judge first; often wrong, so only the trace shows it
    findings: list[Finding]
    left_out: bool = False  # a finding of the first draft had no true quote and was not replaced


class Writing(BaseModel):
    """What the model contributed to the answer. It holds no figure of the statements."""

    choice: Choice | None = None
    readings: dict[str, Reading] = {}  # by task
    failed: str = ""  # why the model could not be used, if so


class Answer(BaseModel):
    text: str  # markdown
    figures: list[Figure] = []  # used in the text, in that order
    findings: list[Finding] = []  # what the text says with the words of the reports
    refused: bool = False
