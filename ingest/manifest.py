"""The list of source files and of the pages that are read.

Run `python -m ingest.manifest data/raw` to compare downloaded files with it.
"""

import hashlib
import sys
from collections import Counter
from pathlib import Path
from typing import Annotated, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, HttpUrl, model_validator

MANIFEST = Path(__file__).with_name("manifest.yaml")

StatementName = Literal[
    "income_statement",
    "other_comprehensive_income",
    "comprehensive_income",
    "balance_sheet",
    "cash_flow",
]
PositiveInt = Annotated[int, Field(gt=0)]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Source(Strict):
    file: str
    url: HttpUrl
    mirror: HttpUrl | None = None
    sha256: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    bytes: PositiveInt


class Pdf(Source):
    pdf_pages: PositiveInt


class PageRange(Strict):
    """PDF pages from 1, both ends included. Printed page = PDF page - printed_offset."""

    pages: tuple[PositiveInt, PositiveInt]
    printed_offset: Annotated[int, Field(ge=0)]

    @model_validator(mode="after")
    def in_order(self) -> "PageRange":
        if self.pages[0] > self.pages[1]:
            raise ValueError(f"page range runs backwards: {self.pages}")
        return self


class Report(Strict):
    id: str
    company: str
    fiscal_year: Annotated[int, Field(ge=2000, le=2100)]
    pdf: Pdf
    esef: Source
    statements: dict[StatementName, PageRange]
    commentary: Annotated[list[PageRange], Field(min_length=1)]
    notes: Annotated[list[PageRange], Field(min_length=1)]

    @model_validator(mode="after")
    def complete(self) -> "Report":
        names = set(self.statements)
        separate = {"income_statement", "other_comprehensive_income"}
        if names - {"balance_sheet", "cash_flow"} not in (separate, {"comprehensive_income"}):
            raise ValueError(f"{self.id}: income statements are missing or listed twice")
        if not {"balance_sheet", "cash_flow"} <= names:
            raise ValueError(f"{self.id}: balance sheet or cash flow is missing")
        ranges = [*self.statements.values(), *self.commentary, *self.notes]
        if (last := max(r.pages[1] for r in ranges)) > self.pdf.pdf_pages:
            raise ValueError(f"{self.id}: page {last} is beyond the end of the PDF")
        pages = Counter(page for r in ranges for page in range(r.pages[0], r.pages[1] + 1))
        if twice := [page for page, times in pages.items() if times > 1]:
            raise ValueError(f"{self.id}: page {min(twice)} is listed twice")
        return self


class Manifest(Strict):
    reports: Annotated[list[Report], Field(min_length=1)]

    @model_validator(mode="after")
    def no_duplicates(self) -> "Manifest":
        ids = [r.id for r in self.reports]
        files = [s.file for r in self.reports for s in (r.pdf, r.esef)]
        if len(set(ids)) < len(ids) or len(set(files)) < len(files):
            raise ValueError("a report id or file name is used twice")
        years = Counter((r.company, r.fiscal_year) for r in self.reports)
        for (company, year), times in years.items():
            if times > 1:
                raise ValueError(f"two reports for {company} {year}: is a year left over?")
        return self


def load(path: Path = MANIFEST) -> Manifest:
    return Manifest.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))


def problem(source: Source, folder: Path) -> str | None:
    """Say what is wrong with a downloaded file, or None if it is the expected one."""
    path = folder / source.file
    if not path.is_file():
        return "missing"
    size = path.stat().st_size
    if size != source.bytes:
        return f"incomplete or changed: {size} bytes, expected {source.bytes}"
    if hashlib.sha256(path.read_bytes()).hexdigest() != source.sha256:
        return "checksum differs"
    return None


def main(folder: Path) -> int:
    failed = False
    for report in load().reports:
        for source in (report.pdf, report.esef):
            found = problem(source, folder)
            failed = failed or found is not None
            print(f"{source.file:<22} {found or 'ok'}  {source.sha256[:12]}")
    return int(failed)


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1])))
