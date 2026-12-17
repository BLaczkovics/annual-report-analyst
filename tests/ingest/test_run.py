"""One command fills the database. It reads only what is new, and gives the same result again."""

import hashlib
import shutil
from collections.abc import Sequence
from pathlib import Path

import duckdb
import pytest

from ingest.database import TABLES
from ingest.manifest import Report
from ingest.run import Outcome, describe, ingest
from tests.ingest.saved import MANIFEST, SavedReader

pytestmark = pytest.mark.req("ING-9")

OLD, NEW = MANIFEST["mvm-2024"], MANIFEST["mvm-2025"]
BOTH = [OLD, NEW]


def embed(texts: Sequence[str]) -> list[list[float]]:
    """Vectors that depend on the text only."""
    return [[hashlib.sha256(text.encode()).digest()[0] / 256] * 1024 for text in texts]


def run(
    path: Path,
    reports: Sequence[Report],
    reader: SavedReader,
    model: str = "some-model",
    again: bool = False,
) -> Outcome:
    return ingest(reports, path, reader, embed, model, again)


def content(path: Path) -> dict[str, list[tuple[object, ...]]]:
    with duckdb.connect(str(path), read_only=True) as db:
        return {table: db.table(table).order("id").fetchall() for table in TABLES}


@pytest.fixture(scope="module")
def complete(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Both reports, read in one run."""
    path = tmp_path_factory.mktemp("complete") / "all.duckdb"
    run(path, BOTH, SavedReader())
    return path


@pytest.fixture
def copy(complete: Path, tmp_path: Path) -> Path:
    """The same, to be changed by a test."""
    return Path(shutil.copy(complete, tmp_path / "a.duckdb"))


def test_second_run_from_scratch_gives_the_same(complete: Path, tmp_path: Path) -> None:
    run(tmp_path / "again.duckdb", BOTH, SavedReader())
    assert content(tmp_path / "again.duckdb") == content(complete)
    assert all(content(complete).values()), "no table is empty"


@pytest.mark.req("ING-11")
def test_unchanged_reports_are_not_read_again(copy: Path) -> None:
    path, reader = copy, SavedReader()
    before = content(path)
    outcome = run(path, BOTH, reader)
    assert reader.read == []
    assert outcome.skipped == [OLD.id, NEW.id]
    assert content(path) == before
    run(path, BOTH, reader, again=True)
    assert reader.read == outcome.skipped
    assert content(path) == before


@pytest.mark.req("ING-11")
def test_added_report_gives_the_same_as_reading_all(complete: Path, tmp_path: Path) -> None:
    """The new report also changes the status of figures in the one before it."""
    path, reader = tmp_path / "a.duckdb", SavedReader()
    run(path, [OLD], reader)
    assert not [row for row in content(path)["facts"] if row[-1] == "restated"]
    reader.read.clear()
    run(path, BOTH, reader)
    assert reader.read == [NEW.id]
    assert content(path) == content(complete)
    restated = {row[1] for row in content(path)["facts"] if row[-1] == "restated"}
    assert restated == {"mvm-2024", "mvm-2025"}


@pytest.mark.req("ING-11")
def test_changed_settings_are_noticed(copy: Path) -> None:
    path, reader = copy, SavedReader()
    pdf = NEW.pdf.model_copy(update={"sha256": "0" * 64})
    run(path, [OLD, NEW.model_copy(update={"pdf": pdf})], reader)
    assert reader.read == [NEW.id]
    reader.read.clear()
    run(path, [OLD], reader, model="another-model")
    assert reader.read == [OLD.id], "vectors of two models do not mix"


def test_run_without_changes_leaves_the_file_alone(copy: Path) -> None:
    """Otherwise every run would look like a change of 10 MB to Git."""
    before = copy.stat()
    run(copy, BOTH, SavedReader())
    assert copy.stat().st_ino == before.st_ino
    assert copy.stat().st_mtime_ns == before.st_mtime_ns
    assert [file.name for file in copy.parent.iterdir()] == [copy.name]


def test_report_taken_out_of_the_manifest_is_gone(copy: Path, tmp_path: Path) -> None:
    run(copy, [OLD], SavedReader())
    run(tmp_path / "one.duckdb", [OLD], SavedReader())
    assert content(copy) == content(tmp_path / "one.duckdb")


def test_one_broken_report_does_not_cost_the_others(tmp_path: Path) -> None:
    path = tmp_path / "a.duckdb"
    outcome = run(path, BOTH, SavedReader(broken=NEW.id))
    assert outcome.failed == {NEW.id: "ValueError: the file cannot be read"}
    assert {row[0] for row in content(path)["reports"]} == {OLD.id}
    assert "the file cannot be read" in "\n".join(describe(outcome))


def test_broken_report_keeps_its_old_data(complete: Path, copy: Path) -> None:
    pdf = NEW.pdf.model_copy(update={"sha256": "0" * 64})
    reports = [OLD, NEW.model_copy(update={"pdf": pdf})]
    assert run(copy, reports, SavedReader(broken=NEW.id)).failed
    assert content(copy) == content(complete)


def test_database_with_other_tables_is_built_anew(complete: Path, tmp_path: Path) -> None:
    path = tmp_path / "old.duckdb"
    with duckdb.connect(str(path)) as db:
        db.execute("CREATE TABLE reports (id VARCHAR, title VARCHAR)")
    run(path, BOTH, SavedReader())
    assert content(path) == content(complete)
    assert [file.name for file in tmp_path.iterdir()] == ["old.duckdb"], "nothing is left over"


@pytest.mark.req("LT-6")
def test_report_shows_figures_checks_second_readings_and_seconds(tmp_path: Path) -> None:
    four = list(MANIFEST.values())
    run(tmp_path / "a.duckdb", four[:3], SavedReader())
    text = "\n".join(describe(run(tmp_path / "a.duckdb", four, SavedReader())))
    assert "| **all** |  | 1160 | 1100 | 28 | 32 | 0 | 332 | 0 | 0 |" in text, "skipped ones too"
    assert "| mvm-2025 | balance sheet | 56 | 62 | pdfplumber |" in text
    assert "mol-2024, mol-2025, mvm-2024: unchanged, not read again" in text
    for stage in ("tables", "second reading", "checks", "passages", "vectors"):
        assert f"| mvm-2025 | {stage} |" in text
