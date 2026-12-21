"""The picture of the table a figure was read from."""

from io import BytesIO
from pathlib import Path

import pytest
from analyst.pictures import SCALE, cited, file_name
from PIL import Image

from analyst.store import Store
from analyst.tools import lookup_fact

DATA = Path(__file__).parents[2] / "data"
STORE = Store(DATA / "analyst.duckdb")


@pytest.mark.req("UI-5")
def test_every_page_with_figures_has_a_picture() -> None:
    assert sorted(path.name for path in (DATA / "pages").iterdir()) == sorted(
        file_name(report, page) for report, page in STORE.statement_pages()
    )


@pytest.mark.req("UI-5")
def test_cited_row_is_marked_and_the_table_is_whole() -> None:
    (fact,) = lookup_fact(STORE, "MOL", "total_assets", [2025]).facts
    assert fact.box and fact.table
    found = cited(DATA / "pages", [fact])
    assert found
    picture = Image.open(BytesIO(found)).convert("RGB")
    top, bottom = fact.table
    assert picture.height >= (bottom - top) * SCALE
    colours = [
        y
        for y in range(picture.height)
        if any(
            max(p) - min(p) > 60
            for p in (picture.getpixel((x, y)) for x in range(0, picture.width, 40))
            if isinstance(p, tuple)
        )
    ]
    height = (fact.box[3] - fact.box[1]) * SCALE
    assert height <= len(colours) <= 2 * height, "one row is marked"


def test_missing_picture_is_no_error(tmp_path: Path) -> None:
    assert cited(tmp_path, lookup_fact(STORE, "MOL", "total_assets", [2025]).facts) is None
