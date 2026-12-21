"""Draws the pages with statements, so that the app can show where a figure stands."""

from pathlib import Path

from analyst.pictures import SCALE, file_name
from ingest.download import fetch
from ingest.manifest import Report


def draw(report: Report, raw: Path, folder: Path, again: bool = False) -> list[str]:
    """Write a picture of each page that is not there yet, and return the names of the new ones.

    After a change of the report, the old ones go first: no picture is better than a wrong one.
    """
    pages = [
        page
        for places in report.statements.values()
        for page in range(places.pages[0], places.pages[1] + 1)
    ]
    names = {file_name(report.id, page) for page in pages}
    for old in folder.glob(file_name(report.id, "*")):
        is_own = old.stem.rsplit("-", 1)[0] == report.id  # and not of "mol-2024-second"
        if is_own and (again or old.name not in names):
            old.unlink()
    wanted = [page for page in pages if not (folder / file_name(report.id, page)).exists()]
    if not wanted:
        return []
    import pypdfium2  # only the image that reads PDFs has it

    folder.mkdir(parents=True, exist_ok=True)
    with pypdfium2.PdfDocument(fetch(report.pdf, raw)) as pdf:
        for page in wanted:
            picture = pdf[page - 1].render(scale=SCALE).to_pil().convert("L")
            picture.save(folder / file_name(report.id, page), lossless=True)
    return [file_name(report.id, page) for page in wanted]
