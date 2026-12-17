"""The things the parts of the app hand to each other."""

from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Company = Literal["MOL", "MVM"]
Year = Literal[2023, 2024, 2025]
Status = Literal["validated", "unchecked", "restated", "failed"]
Item = Literal[
    "total_assets",
    "non_current_assets",
    "current_assets",
    "property_plant_equipment",
    "inventories",
    "cash",
    "equity",
    "total_liabilities",
    "non_current_liabilities",
    "current_liabilities",
    "long_term_debt",
    "short_term_debt",
]

SCALE_NAMES = {1: "", 10**3: " thousand", 10**6: " million", 10**9: " billion"}


class SumCheck(BaseModel):
    """A sum of the statement that covers a figure, such as: Total assets = ..."""

    model_config = ConfigDict(frozen=True)

    rule: str
    passed: bool


class Fact(BaseModel):
    """One figure of a report, with the place it was printed."""

    model_config = ConfigDict(frozen=True)

    id: str
    company: Company
    report: str  # title of the report
    statement: str
    label: str  # as printed
    item: Item | None
    year: int
    value: Decimal  # in full units
    printed: str
    currency: str
    scale: int
    page_pdf: int
    page_printed: int
    parser: str
    status: Status
    checks: tuple[SumCheck, ...]  # the sums that cover it

    @property
    def amount(self) -> str:
        return f"{self.currency} {self.printed}{SCALE_NAMES[self.scale]}"


class Passage(BaseModel):
    """A piece of commentary or of the notes. Figures in it are not checked by any sum."""

    model_config = ConfigDict(frozen=True)

    id: str
    company: Company
    report: str  # title of the report
    year: int  # financial year of the report
    kind: Literal["commentary", "notes"]
    section: str  # the headings above it
    text: str
    page_pdf: int
    page_printed: int
    score: float  # cosine similarity with the search, 1 is the same direction


class FactStep(BaseModel):
    """Look up one line of the statements of one company, for one or more years."""

    kind: Literal["fact"]
    company: Company
    item: Item
    years: list[Year] = Field(min_length=1, max_length=3)


class Plan(BaseModel):
    answerable: bool
    steps: list[FactStep] = Field(max_length=6)

    @property
    def out_of_scope(self) -> bool:
        return not self.answerable or not self.steps


class StepResult(BaseModel):
    facts: list[Fact] = []
    missing: list[str] = []  # what was asked for and is not there


class Answer(BaseModel):
    text: str
    facts: list[Fact] = []  # the figures used in the text, in that order
    refused: bool = False
