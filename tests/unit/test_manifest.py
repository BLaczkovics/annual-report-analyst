"""The manifest is complete, and downloaded files are the ones it names."""

import copy
from pathlib import Path
from typing import Any

import pytest
import yaml
from pydantic import ValidationError

from ingest.manifest import MANIFEST, Manifest, Source, load, problem

RAW = Path(__file__).parents[2] / "data" / "raw"
SOURCES = [s for r in load().reports for s in (r.pdf, r.esef)]


@pytest.fixture
def raw_manifest() -> Any:
    return copy.deepcopy(yaml.safe_load(MANIFEST.read_text(encoding="utf-8")))


@pytest.mark.req("CO-2")
def test_two_companies_with_two_years_each() -> None:
    found = {(r.company, r.fiscal_year) for r in load().reports}
    assert found == {("MOL", 2024), ("MOL", 2025), ("MVM", 2024), ("MVM", 2025)}


@pytest.mark.req("CO-2")
@pytest.mark.parametrize("field", ["url", "sha256", "bytes", "pdf_pages"])
def test_missing_source_detail_is_rejected(raw_manifest: Any, field: str) -> None:
    del raw_manifest["reports"][0]["pdf"][field]
    with pytest.raises(ValidationError, match=field):
        Manifest.model_validate(raw_manifest)


@pytest.mark.req("CO-2")
@pytest.mark.parametrize("statement", ["income_statement", "balance_sheet", "cash_flow"])
def test_missing_statement_is_rejected(raw_manifest: Any, statement: str) -> None:
    del raw_manifest["reports"][0]["statements"][statement]
    with pytest.raises(ValidationError, match="missing"):
        Manifest.model_validate(raw_manifest)


def test_page_beyond_the_end_is_rejected(raw_manifest: Any) -> None:
    raw_manifest["reports"][0]["commentary"][0]["pages"] = [6, 9999]
    with pytest.raises(ValidationError, match="beyond the end"):
        Manifest.model_validate(raw_manifest)


@pytest.mark.req("CO-2")
def test_every_report_names_its_notes(raw_manifest: Any) -> None:
    assert all(report.notes for report in load().reports)
    del raw_manifest["reports"][0]["notes"]
    with pytest.raises(ValidationError, match="notes"):
        Manifest.model_validate(raw_manifest)


@pytest.mark.req("CO-2")
def test_year_left_over_from_a_copied_entry_is_rejected(raw_manifest: Any) -> None:
    """The new report would be cited as last year's, and could not be told from it."""
    first, second = raw_manifest["reports"][:2]
    second["company"], second["fiscal_year"] = first["company"], first["fiscal_year"]
    with pytest.raises(ValidationError, match="two reports for MOL 2024"):
        Manifest.model_validate(raw_manifest)


@pytest.mark.req("CO-2")
def test_page_listed_twice_is_rejected(raw_manifest: Any) -> None:
    """A page that is both a statement and a note would be read twice, once without checks."""
    raw_manifest["reports"][0]["notes"][0]["pages"] = [55, 130]
    with pytest.raises(ValidationError, match="page 55 is listed twice"):
        Manifest.model_validate(raw_manifest)


def test_file_used_twice_is_rejected(raw_manifest: Any) -> None:
    reports = raw_manifest["reports"]
    reports[1]["pdf"]["file"] = reports[0]["pdf"]["file"]
    with pytest.raises(ValidationError, match="used twice"):
        Manifest.model_validate(raw_manifest)


@pytest.mark.req("CO-1")
def test_cut_off_download_is_noticed(tmp_path: Path) -> None:
    """The exchange server closed connections early and still answered 200."""
    source = Source.model_validate(
        {"file": "a.pdf", "url": "https://example.org/a.pdf", "sha256": "0" * 64, "bytes": 10}
    )
    assert problem(source, tmp_path) == "missing"
    (tmp_path / "a.pdf").write_bytes(b"12345")
    assert problem(source, tmp_path) == "incomplete or changed: 5 bytes, expected 10"
    (tmp_path / "a.pdf").write_bytes(b"1234567890")
    assert problem(source, tmp_path) == "checksum differs"


@pytest.mark.req("CO-1")
@pytest.mark.parametrize("source", SOURCES, ids=lambda s: s.file)
def test_downloaded_file_matches(source: Source) -> None:
    if not (RAW / source.file).is_file():
        pytest.skip("not downloaded here")
    assert problem(source, RAW) is None
