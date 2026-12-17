"""The database in the repository is complete, and the app finds figures and passages in it."""

from decimal import Decimal
from pathlib import Path

import duckdb
import pytest

from analyst.config import Settings
from analyst.store import Store
from analyst.types import SumCheck
from ingest.chunk import Kind
from ingest.chunk import Passage as Chunk
from ingest.database import create, write_passages
from ingest.run import ingest
from tests.ingest.saved import MANIFEST, SavedReader

ROOT = Path(__file__).parents[2]
DATABASE = ROOT / "data" / "analyst.duckdb"


def read(table: str) -> list[tuple[object, ...]]:
    with duckdb.connect(str(DATABASE), read_only=True) as db:
        return db.table(table).order("id").fetchall()


@pytest.mark.req("ING-9", "ING-10")
def test_committed_figures_are_what_the_program_makes_of_the_reports(tmp_path: Path) -> None:
    """Nobody has changed the file, and nobody has forgotten to write it again."""
    path = tmp_path / "new.duckdb"
    ingest(list(MANIFEST.values()), path, SavedReader(), lambda texts: [[0.0] * 1024] * len(texts),
           Settings().embedding_model)  # fmt: skip
    with duckdb.connect(str(path), read_only=True) as db:
        for table in ("reports", "facts", "checks"):
            assert db.table(table).order("id").fetchall() == read(table), table


@pytest.mark.req("ING-8")
def test_every_page_to_be_searched_has_a_passage() -> None:
    with duckdb.connect(str(DATABASE), read_only=True) as db:
        found = set(db.execute("SELECT report_id, kind, page_pdf FROM chunks").fetchall())
    for report in MANIFEST.values():
        for kind, places in (("commentary", report.commentary), ("notes", report.notes)):
            pages = {page for p in places for page in range(p.pages[0], p.pages[1] + 1)}
            missing = pages - {page for id_, k, page in found if (id_, k) == (report.id, kind)}
            assert not missing, f"{report.id}, {kind}"


def test_figure_comes_with_its_source() -> None:
    fact = Store(DATABASE).fact("MOL", "total_assets", 2025)
    assert fact is not None
    assert fact.value == Decimal(8_193_438_000_000)
    assert fact.amount == "HUF 8,193,438 million"
    assert (fact.page_pdf, fact.page_printed, fact.status) == (199, 199, "validated")
    rule = "Total assets = Total non-current assets + Total current assets"
    assert SumCheck(rule=rule, passed=True) in fact.checks


@pytest.mark.req("ING-5")
def test_changed_figure_comes_from_the_later_report() -> None:
    fact = Store(DATABASE).fact("MVM", "total_assets", 2024)
    assert fact is not None
    assert (fact.report, fact.printed) == ("MVM annual report 2025", "5,704,646")
    assert fact.status == "restated"


def test_unknown_figure_is_none() -> None:
    assert Store(DATABASE).fact("MVM", "cash", 2022) is None


@pytest.fixture
def searchable(tmp_path: Path) -> Store:
    """Four passages whose vectors point into known directions."""
    path = tmp_path / "search.duckdb"
    with create(path) as db:
        for report_id, company, year in (("mol-2025", "MOL", 2025), ("mvm-2025", "MVM", 2025)):
            db.execute(
                "INSERT INTO reports VALUES (?, ?, ?, ?, '', '', '')",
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
