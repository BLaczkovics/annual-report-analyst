"""The picture of the table a figure was read from."""

from io import BytesIO
from pathlib import Path

import pytest
from PIL import Image, ImageChops

from analyst.pictures import ABOVE, MARGIN, SCALE, cited, file_name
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
    left, upper, right, lower = (side * SCALE for side in fact.box)
    over, beside = max(0, (top - ABOVE) * SCALE), MARGIN * SCALE  # what was cut off
    assert marked(picture, 60)[1::2] == pytest.approx((upper - over, lower - over), abs=6)
    figure = (left - beside, upper - over, right - beside, lower - over)
    assert marked(picture, 150) == pytest.approx(figure, abs=8), "darker than the rest of its row"


def marked(picture: Image.Image, strength: int) -> tuple[int, int, int, int]:
    """Left, top, right and bottom of what has at least this much colour."""
    red, _, blue = picture.split()
    box = ImageChops.subtract(red, blue).point(lambda v: 255 if v >= strength else 0).getbbox()
    assert box
    return box


def test_missing_picture_is_no_error(tmp_path: Path) -> None:
    assert cited(tmp_path, lookup_fact(STORE, "MOL", "total_assets", [2025]).facts) is None
