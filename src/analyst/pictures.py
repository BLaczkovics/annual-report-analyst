"""Pictures of the tables that figures were read from. `ingest` draws the pages."""

from collections.abc import Sequence
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw

from analyst.types import Fact

SCALE = 2  # pixels for each point of the page
ABOVE = 80  # points above the first figure, where the title and the years stand
BELOW = 14
MARGIN = 36
ROW, FIGURE = "#fff3b0", "#ffc83d"


def file_name(report: str, page: int | str) -> str:
    return f"{report}-{page}.webp"


def cited(folder: Path, facts: Sequence[Fact]) -> bytes | None:
    """The table with these figures of one page marked, or None if there is no picture."""
    fact = facts[0]
    path = folder / file_name(fact.id.split("/")[0], fact.page_pdf)
    if not path.exists() or fact.table is None:
        return None
    page = Image.open(path).convert("RGB")
    marks = Image.new("RGB", page.size, "white")
    draw = ImageDraw.Draw(marks)
    boxes = [[side * SCALE for side in fact.box] for fact in facts if fact.box]
    for _, top, right, bottom in boxes:
        draw.rectangle(((MARGIN + 14) * SCALE, top - 2, right + 4, bottom + 2), fill=ROW)
    for left, top, right, bottom in boxes:
        draw.rectangle((left - 4, top - 2, right + 4, bottom + 2), fill=FIGURE)
    top, bottom = fact.table
    region = (
        MARGIN * SCALE,
        max(0, int((top - ABOVE) * SCALE)),
        page.width - MARGIN * SCALE,
        min(page.height, int((bottom + BELOW) * SCALE)),
    )
    buffer = BytesIO()
    ImageChops.multiply(page, marks).crop(region).save(buffer, "PNG")
    return buffer.getvalue()
