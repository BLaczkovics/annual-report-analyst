"""Read-only access to the figures in the DuckDB file."""

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

import duckdb

from analyst.types import Fact, Passage, is_turned

_FACTS = """
    SELECT f.id, r.company, r.title AS report, f.statement, f.label, f.item, f.year, f.value,
           f.value_printed AS printed, f.currency, f.scale, f.page_pdf, f.page_printed,
           f.occurrence, f.parser, f.remark, f.status, r.url, f.bbox AS box,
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


_LINES = """
    SELECT r.company, f.statement, f.label, f.occurrence, max(f.item) AS item,
           list((r.fiscal_year, f.year, f.value) ORDER BY r.fiscal_year, f.year) AS printed
    FROM facts f JOIN reports r ON r.id = f.report_id
    GROUP BY ALL ORDER BY r.company, f.statement, max(r.fiscal_year) DESC, min(f.row_no),
             f.label, f.occurrence
"""

# The total a line belongs to, by the shortest sum of its statement
_TOTALS = """
    SELECT f.label, f.occurrence, arg_min(t.label, [len(c.fact_ids), t.row_no])
    FROM facts f JOIN reports r ON r.id = f.report_id
    JOIN checks c ON c.passed AND len(c.signs) > 1 AND list_contains(c.fact_ids[2:], f.id)
    JOIN facts t ON t.id = c.fact_ids[1] AND t.statement = f.statement
    WHERE r.company = ? AND f.statement = ?
    GROUP BY ALL
"""


# Every line of a sum with its sign, and the total of that sum
_PARTS_OF = """
    SELECT DISTINCT r.company, t.statement, t.label, t.occurrence, f.statement, f.label,
           f.occurrence, c.sign, t.item, t.value, f.item, f.value
    FROM (SELECT fact_ids[1] AS total, unnest(fact_ids[2:]) AS id, unnest(signs[2:]) AS sign
          FROM checks WHERE passed AND len(signs) > 1) c
    JOIN facts t ON t.id = c.total JOIN facts f ON f.id = c.id AND f.statement = t.statement
    JOIN reports r ON r.id = t.report_id
"""


@dataclass(frozen=True)
class Line:
    """A line of the statements under a name that no other line of the company has."""

    name: str  # as printed, with the place if the label stands in two places
    key: str  # its name in the app, or the same as above
    statement: str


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

        self._places: dict[tuple[str, str], list[tuple[str, str, int]]] = {}
        self._names: dict[tuple[str, str, str, int], str] = {}
        self.lines: dict[str, list[Line]] = {company: [] for company in self.companies}
        self._name_lines()
        self.parts_of = self._sums()

    def _name_lines(self) -> None:
        """Give every line one name. A line that two statements repeat counts once."""
        rows = self._connection.execute(_LINES).fetchall()
        same: dict[tuple[str, str], list[tuple[str, int, str | None, dict[object, Decimal]]]] = {}
        for company, statement, label, occurrence, item, printed in rows:
            values: dict[object, Decimal] = {(report, year): v for report, year, v in printed}
            same.setdefault((company, label), []).append((statement, occurrence, item, values))
        balances: dict[str, list[str]] = {company: [] for company in self.companies}
        for company, statement, label, *_ in rows:
            if statement == "balance_sheet":
                balances[company].append(label)
        for (company, label), found in same.items():
            found.sort(key=lambda one: one[2] is None)  # the one with a name in the app first
            kept: list[tuple[str, int, str | None, dict[object, Decimal]]] = []
            copies: list[tuple[tuple[str, int], int]] = []
            for one in found:
                twin = next((n for n, other in enumerate(kept) if one[3] == other[3]), None)
                if twin is None:
                    kept.append(one)
                else:
                    copies.append(((one[0], one[1]), twin))
            names = [
                label if item or len(kept) == 1 else self._placed(company, label, one, kept)
                for one in kept
                for item in one[2:3]
            ]
            if kept[0][0] == "cash_flow" and any(
                other.casefold().endswith(f" {label.casefold()}") for other in balances[company]
            ):
                names[0] = f"{label} (cash flow)"  # "Loans and borrowings" that were taken up
            for (statement, occurrence, item, values), name in zip(kept, names, strict=True):
                self._names[company, statement, label, occurrence] = name
                self._places.setdefault((company, name), []).append((statement, label, occurrence))
                if any(values.values()) and names.count(name) == 1:
                    self.lines[company].append(Line(name, item or name, statement))
            for (statement, occurrence), twin in copies:
                self._names[company, statement, label, occurrence] = names[twin]

    def _sums(self) -> dict[str, dict[str, dict[str, int]]]:
        """For every total the lines that are in it, also those in the totals below it.

        With 1 if a higher amount of the line makes the total higher, -1 if it makes it lower, and
        0 if that is not the same in every report.
        """
        direct: dict[str, dict[str, dict[str, int]]] = {company: {} for company in self.companies}
        for row in self._connection.execute(_PARTS_OF).fetchall():
            company, total, part = row[0], row[1:4], row[4:7]
            sign, total_item, total_value, item, value = row[7:]
            if is_turned(item, part[1], part[0], value):
                sign = -sign
            if is_turned(total_item, total[1], total[0], total_value):
                sign = -sign
            parts = direct[company].setdefault(self._key(company, *total), {})
            key = self._key(company, *part)
            parts[key] = sign if parts.get(key, sign) == sign else 0

        def below(company: str, key: str, above: frozenset[str]) -> dict[str, int]:
            found: dict[str, int] = {}
            for one, sign in direct[company].get(key, {}).items():
                if one in above:
                    continue
                inside = below(company, one, above | {key})
                for part, own in [(one, 1), *inside.items()]:
                    known = found.get(part, sign * own)
                    found[part] = known if known == sign * own else 0
            return found

        return {
            company: {key: below(company, key, frozenset({key})) for key in totals}
            for company, totals in direct.items()
        }

    def _key(self, company: str, statement: str, label: str, occurrence: int) -> str:
        name = self._names[company, statement, label, occurrence]
        return next((one.key for one in self.lines[company] if one.name == name), name)

    def _placed(
        self,
        company: str,
        label: str,
        one: tuple[str, int, str | None, dict[object, Decimal]],
        others: Sequence[tuple[str, int, str | None, dict[object, Decimal]]],
    ) -> str:
        """The label with its statement, or with the total it is a part of."""
        statement, occurrence = one[:2]
        if sum(other[0] == statement for other in others) == 1:
            return f"{label} ({statement.replace('_', ' ')})"
        totals = self._connection.execute(_TOTALS, [company, statement]).fetchall()
        total = next((t for name, n, t in totals if (name, n) == (label, occurrence)), None)
        return f"{label} (in {total})" if total else f"{label} ({statement.replace('_', ' ')})"

    def fact(self, company: str, item: str, year: int) -> Fact | None:
        """Return the figure from the latest report that has it."""
        return next(iter(self.versions(company, item, year)), None)

    def versions(self, company: str, item: str, year: int) -> list[Fact]:
        """Return the figure from every report that has it, the latest first."""
        if (company, item) in self._places:  # the label of a line without a name in the app
            statement, label, occurrence = self._places[company, item][0]
            where = (
                "WHERE r.company = ? AND f.statement = ? AND f.label = ? AND f.occurrence = ?"
                " AND f.year = ? ORDER BY r.fiscal_year DESC"
            )
            return self._facts(where, [company, statement, label, occurrence, year])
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
        found = [dict(zip(names, row, strict=True)) for row in rows]
        for one in found:
            place = one["company"], one["statement"], one["label"], one.pop("occurrence")
            one["line"] = self._names[place]
        return [Fact.model_validate(one) for one in found]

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
