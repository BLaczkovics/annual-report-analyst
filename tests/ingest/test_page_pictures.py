"""Pictures of the pages with statements, which the app shows beside a figure."""

import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from PIL import Image, ImageChops

from analyst.pictures import file_name
from ingest.manifest import Report
from ingest.pictures import draw
from ingest.run import Outcome, describe, draw_all
from tests.ingest.saved import MANIFEST

ROOT = Path(__file__).parents[2]
RAW = ROOT / "data" / "raw"


@pytest.mark.req("UI-5")
@pytest.mark.parametrize("report_id", MANIFEST)
def test_committed_pictures_are_the_pages_of_the_pdf(report_id: str, tmp_path: Path) -> None:
    report = MANIFEST[report_id]
    pytest.importorskip("pypdfium2")
    if not (RAW / report.pdf.file).exists():
        pytest.skip("the report is not downloaded")
    names = draw(report, RAW, tmp_path)
    pages = [p for r in report.statements.values() for p in range(r.pages[0], r.pages[1] + 1)]
    assert names == [file_name(report.id, page) for page in pages]
    for name in names:
        new, committed = (Image.open(folder / name) for folder in (tmp_path, ROOT / "data/pages"))
        assert not ImageChops.difference(new.convert("L"), committed.convert("L")).getbbox()
    assert draw(report, RAW, tmp_path) == [], "a picture that is there is not drawn again"


def fake(monkeypatch: pytest.MonkeyPatch, broken: str = "") -> None:
    """Pages without PDFs. One report cannot be downloaded."""

    class Page:
        def render(self, scale: int) -> "Page":
            return self

        def to_pil(self) -> Image.Image:
            return Image.new("RGB", (8, 8), "white")

    class Pdf:
        def __init__(self, path: Path) -> None: ...
        def __enter__(self) -> "Pdf":
            return self

        def __exit__(self, *_: object) -> None: ...
        def __getitem__(self, number: int) -> Page:
            return Page()

    def fetch(pdf: Any, raw: Path) -> Path:
        if broken and broken in pdf.file:
            raise ValueError("not complete after 10 attempts")
        return raw / str(pdf.file)

    monkeypatch.setattr("ingest.pictures.fetch", fetch)
    monkeypatch.setitem(sys.modules, "pypdfium2", SimpleNamespace(PdfDocument=Pdf))


REPORTS = list(MANIFEST.values())
FIRST, SECOND = REPORTS[0], REPORTS[-1]


def names(report: Report) -> set[str]:
    places = report.statements.values()
    return {file_name(report.id, p) for r in places for p in range(r.pages[0], r.pages[1] + 1)}


@pytest.mark.req("UI-5", "ING-7")
def test_report_without_pdf_does_not_cost_the_others_their_pictures(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake(monkeypatch, broken=FIRST.pdf.file)
    outcome = Outcome()
    draw_all(REPORTS, outcome, tmp_path, tmp_path)
    assert {path.name for path in tmp_path.iterdir()} == set().union(*map(names, REPORTS[1:]))
    assert FIRST.id in outcome.no_pictures
    assert f"**{FIRST.id}: no pictures" in "\n".join(describe(outcome))


@pytest.mark.req("UI-5", "ING-7")
def test_old_picture_never_stays_after_a_report_has_changed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    for name in (*names(FIRST), *names(SECOND), f"{SECOND.id}-999.webp", "gone-2020-1.webp"):
        (tmp_path / name).write_bytes(b"old")
    fake(monkeypatch, broken=SECOND.pdf.file)
    draw_all([FIRST, SECOND], Outcome(skipped=[FIRST.id]), tmp_path, tmp_path)
    assert {path.name for path in tmp_path.iterdir()} == names(FIRST), "missing, not wrong"
    fake(monkeypatch)
    draw_all([FIRST, SECOND], Outcome(skipped=[FIRST.id, SECOND.id]), tmp_path, tmp_path)
    assert {path.name for path in tmp_path.iterdir()} == names(FIRST) | names(SECOND)


@pytest.mark.req("UI-5")
def test_report_that_could_not_be_read_keeps_its_pictures(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake(monkeypatch)
    for name in names(FIRST):
        (tmp_path / name).write_bytes(b"old")
    draw_all([FIRST], Outcome(failed={FIRST.id: "ValueError"}), tmp_path, tmp_path)
    assert {path.read_bytes() for path in tmp_path.iterdir()} == {b"old"}


@pytest.mark.req("UI-5")
def test_reports_with_similar_names_keep_their_own_pictures(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake(monkeypatch)
    longer = FIRST.model_copy(update={"id": f"{FIRST.id}-restated"})
    draw_all([longer, FIRST], Outcome(), tmp_path, tmp_path)
    assert {path.name for path in tmp_path.iterdir()} == names(FIRST) | names(longer)
