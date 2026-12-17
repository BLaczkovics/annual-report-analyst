"""The database in the repository is what the hand-checked statement gives."""

from decimal import Decimal
from pathlib import Path

import duckdb
import pytest
import yaml

from analyst.store import Store
from ingest.chunk import Kind, write_passages
from ingest.chunk import Passage as Chunk
from ingest.seed import SCHEMA, SEED, build

ROOT = Path(__file__).parents[2]
DATABASE = ROOT / "data" / "analyst.duckdb"


def rows(path: Path, table: str) -> list[tuple[object, ...]]:
    with duckdb.connect(str(path), read_only=True) as db:
        return db.table(table).order("id").fetchall()


def test_committed_database_matches_the_statement(tmp_path: Path) -> None:
    build(tmp_path / "new.duckdb", yaml.safe_load(SEED.read_text(encoding="utf-8")))
    for table in ("reports", "facts", "checks"):
        assert rows(tmp_path / "new.duckdb", table) == rows(DATABASE, table)
    assert len(rows(DATABASE, "facts")) == 40


@pytest.mark.parametrize("row", [0, 17, 39])
def test_one_wrong_digit_stops_the_build(tmp_path: Path, row: int) -> None:
    seed = yaml.safe_load(SEED.read_text(encoding="utf-8"))
    printed = seed["rows"][row]["printed"]
    seed["rows"][row]["printed"] = printed[:-1] + str((int(printed[-1]) + 1) % 10)
    with pytest.raises(ValueError, match="the parts add up to"):
        build(tmp_path / "new.duckdb", seed)


def test_figure_comes_with_its_source() -> None:
    fact = Store(DATABASE).fact("MOL", "total_assets", 2025)
    assert fact is not None
    assert fact.value == Decimal(8_193_438_000_000)
    assert fact.amount == "HUF 8,193,438 million"
    assert (fact.page_pdf, fact.page_printed, fact.status) == (199, 199, "validated")
    assert "Total assets = Total non-current assets + Total current assets" in fact.checks


def test_unknown_figure_is_none() -> None:
    assert Store(DATABASE).fact("MVM", "cash", 2025) is None


@pytest.fixture
def searchable(tmp_path: Path) -> Store:
    """Four passages whose vectors point into known directions."""
    path = tmp_path / "search.duckdb"
    with duckdb.connect(str(path)) as db:
        db.execute(SCHEMA)
        for report_id, company, year in (("mol-2025", "MOL", 2025), ("mvm-2025", "MVM", 2025)):
            db.execute(
                "INSERT INTO reports VALUES (?, ?, ?, ?, '', '')",
                [report_id, company, year, f"{company} annual report {year}"],
            )
        rows: list[tuple[str, Kind, int, tuple[float, float]]] = [
            ("mol-2025", "commentary", 8, (1.0, 0.0)),
            ("mol-2025", "notes", 216, (0.8, 0.6)),
            ("mol-2025", "notes", 251, (0.0, 1.0)),
            ("mvm-2025", "notes", 109, (1.0, 0.0)),
        ]
        found = [
            Chunk(report, kind, 0, "Debt", "text", page, page - 4) for report, kind, page, _ in rows
        ]
        write_passages(db, found, [[*vector, *[0.0] * 1022] for *_, vector in rows])
    return Store(path)


@pytest.mark.req("ING-8", "RAG-3")
def test_nearest_passages_of_one_company_come_first(searchable: Store) -> None:
    found = searchable.search("MOL", [2025], [2.0, *[0.0] * 1023], limit=2)
    assert [passage.page_pdf for passage in found] == [8, 216]
    assert [round(passage.score, 2) for passage in found] == [1.0, 0.8]
    first = found[0]
    assert (first.company, first.report, first.year) == ("MOL", "MOL annual report 2025", 2025)
    assert (first.kind, first.section, first.page_printed) == ("commentary", "Debt", 4)


@pytest.mark.req("RAG-3")
def test_search_stays_inside_company_and_year(searchable: Store) -> None:
    vector = [1.0, *[0.0] * 1023]
    assert {p.company for p in searchable.search("MVM", [2024, 2025], vector)} == {"MVM"}
    assert searchable.search("MVM", [2024], vector) == []


def test_database_cannot_be_changed() -> None:
    with pytest.raises(duckdb.Error, match="read-only"):
        Store(DATABASE)._connection.execute("DELETE FROM facts")
