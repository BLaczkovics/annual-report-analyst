"""Pictures of the pages with statements, which the app shows beside a figure."""

from pathlib import Path

import pytest
from analyst.pictures import file_name
from ingest.pictures import draw
from PIL import Image, ImageChops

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
