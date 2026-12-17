"""The database in the repository is what the hand-checked statement gives."""

from decimal import Decimal
from pathlib import Path

import duckdb
import pytest
import yaml

from analyst.store import Store
from ingest.seed import SEED, build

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


def test_database_cannot_be_changed() -> None:
    with pytest.raises(duckdb.Error, match="read-only"):
        Store(DATABASE)._connection.execute("DELETE FROM facts")
