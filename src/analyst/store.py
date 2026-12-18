"""Read-only access to the figures in the DuckDB file."""

from collections.abc import Sequence
from pathlib import Path

import duckdb

from analyst.types import Fact, Item, Passage

_FACT = """
    SELECT f.id, r.company, r.title AS report, f.statement, f.label, f.item, f.year, f.value,
           f.value_printed AS printed, f.currency, f.scale, f.page_pdf, f.page_printed,
           f.parser, f.status,
           (SELECT coalesce(list({'rule': c.rule, 'passed': c.passed} ORDER BY c.id), [])
            FROM checks c WHERE list_contains(c.fact_ids, f.id)) AS checks
    FROM facts f JOIN reports r ON r.id = f.report_id
    WHERE r.company = ? AND f.item = ? AND f.year = ?
    ORDER BY r.fiscal_year DESC
"""

_SEARCH = """
    SELECT c.id, r.company, r.title AS report, r.fiscal_year AS year, c.kind, c.section, c.text,
           c.page_pdf, c.page_printed,
           array_cosine_similarity(c.embedding, $vector::FLOAT[1024]) AS score
    FROM chunks c JOIN reports r ON r.id = c.report_id
    WHERE r.company = $company AND list_contains($years, r.fiscal_year)
    ORDER BY score DESC, c.id
    LIMIT $limit
"""


class Store:
    def __init__(self, path: Path) -> None:
        self._connection = duckdb.connect(str(path), read_only=True)
        db = self._connection
        # A new report adds its company and years here, so the app needs no change for it.
        self.reports: dict[str, tuple[int, ...]] = {
            str(company): tuple(years)
            for company, years in db.execute(
                "SELECT company, list(fiscal_year ORDER BY fiscal_year) FROM reports"
                " GROUP BY company ORDER BY company"
            ).fetchall()
        }
        self.companies = list(self.reports)
        self.report_years = sorted({year for years in self.reports.values() for year in years})
        self.years = [
            int(year)
            for (year,) in db.execute("SELECT DISTINCT year FROM facts ORDER BY 1").fetchall()
        ]

    def fact(self, company: str, item: Item, year: int) -> Fact | None:
        """Return the figure from the latest report that has it."""
        cursor = self._connection.cursor()  # one for each call, so threads do not mix
        row = cursor.execute(_FACT, [company, item, year]).fetchone()
        if row is None:
            return None
        names = [column[0] for column in cursor.description or []]
        return Fact.model_validate(dict(zip(names, row, strict=True)))

    def search(
        self,
        company: str,
        years: Sequence[int],
        vector: Sequence[float],
        limit: int | None = None,
    ) -> list[Passage]:
        """Return the passages of the company's reports for these years, the closest first."""
        cursor = self._connection.cursor()
        values = {"company": company, "years": list(years), "vector": list(vector), "limit": limit}
        rows = cursor.execute(_SEARCH, values).fetchall()
        names = [column[0] for column in cursor.description or []]
        return [Passage.model_validate(dict(zip(names, row, strict=True))) for row in rows]
