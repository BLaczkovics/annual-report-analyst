"""Read-only access to the figures in the DuckDB file."""

from collections.abc import Sequence
from pathlib import Path

import duckdb

from analyst.types import Fact, Item, Passage

_FACTS = """
    SELECT f.id, r.company, r.title AS report, f.statement, f.label, f.item, f.year, f.value,
           f.value_printed AS printed, f.currency, f.scale, f.page_pdf, f.page_printed,
           f.parser, f.remark, f.status, r.url, f.bbox AS box,
           (SELECT [min(o.bbox[2]), max(o.bbox[4])] FROM facts o
            WHERE f.bbox IS NOT NULL AND o.bbox IS NOT NULL
            AND o.report_id = f.report_id AND o.page_pdf = f.page_pdf HAVING count(*) > 0
           ) AS "table",
           (SELECT coalesce(list({
                'rule': c.rule, 'passed': c.passed, 'between_statements':
                len(list_distinct([string_split(id, '/')[2] FOR id IN c.fact_ids])) > 1
            } ORDER BY c.id), [])
            FROM checks c WHERE list_contains(c.fact_ids, f.id)) AS checks
    FROM facts f JOIN reports r ON r.id = f.report_id
"""

# The rule that says what a total is made of. The first one wins, as in ingest/companies.
_PARTS = """
    SELECT unnest(fact_ids) AS id, unnest(signs) AS sign
    FROM (SELECT * FROM checks WHERE fact_ids[1] = ? AND passed AND len(signs) > 1
          AND len(list_distinct([string_split(id, '/')[2] FOR id IN fact_ids])) = 1
          ORDER BY id LIMIT 1)
"""

_SEARCH = """
    SELECT c.id, r.company, r.title AS report, r.fiscal_year AS year, c.kind, c.section, c.text,
           c.page_pdf, c.page_printed, r.url,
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
        self.figure_years: dict[str, tuple[int, ...]] = {
            str(company): tuple(years)
            for company, years in db.execute(
                "SELECT r.company, list(DISTINCT f.year ORDER BY f.year) FROM facts f"
                " JOIN reports r ON r.id = f.report_id GROUP BY r.company"
            ).fetchall()
        }
        self.years = [
            int(year)
            for (year,) in db.execute("SELECT DISTINCT year FROM facts ORDER BY 1").fetchall()
        ]

    def fact(self, company: str, item: Item, year: int) -> Fact | None:
        """Return the figure from the latest report that has it."""
        return next(iter(self.versions(company, item, year)), None)

    def versions(self, company: str, item: Item, year: int) -> list[Fact]:
        """Return the figure from every report that has it, the latest first."""
        where = "WHERE r.company = ? AND f.item = ? AND f.year = ? ORDER BY r.fiscal_year DESC"
        return self._facts(where, [company, item, year])

    def parts(self, total: Fact) -> list[tuple[int, Fact]]:
        """Return the lines that add up to a total, with 1 or -1. Empty if no sum says so."""
        cursor = self._connection.cursor()
        signs = dict(cursor.execute(_PARTS, [total.id]).fetchall())
        found = self._facts("WHERE list_contains(?, f.id) ORDER BY f.row_no", [list(signs)])
        return [(signs[fact.id], fact) for fact in found if fact.id != total.id]

    def statement_pages(self) -> list[tuple[str, int]]:
        """The report and the PDF page of every table that figures were read from."""
        query = "SELECT DISTINCT report_id, page_pdf FROM facts ORDER BY ALL"
        return self._connection.cursor().execute(query).fetchall()

    def _facts(self, where: str, values: list[object]) -> list[Fact]:
        cursor = self._connection.cursor()  # one for each call, so threads do not mix
        rows = cursor.execute(_FACTS + where, values).fetchall()
        names = [column[0] for column in cursor.description or []]
        return [Fact.model_validate(dict(zip(names, row, strict=True))) for row in rows]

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
