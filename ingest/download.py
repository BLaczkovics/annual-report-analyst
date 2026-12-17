"""Get the files named in the manifest. A file counts only when length and checksum are right."""

import sys
import time
from pathlib import Path

import httpx

from ingest.manifest import Source, problem

ATTEMPTS = 10


def fetch(source: Source, folder: Path, pause: float = 2) -> Path:
    """Return the file, downloaded if it is not there.

    The server of the stock exchange often closes the connection early, so a download continues
    where the last one stopped. A file with other content is reported, never replaced.
    """
    path = folder / source.file
    if not path.exists():
        part = path.with_name(f"{path.name}.part")
        folder.mkdir(parents=True, exist_ok=True)
        _download(source, part, pause)
        part.rename(path)
    if found := problem(source, folder):
        raise ValueError(f"{path}: {found}")
    return path


def _download(source: Source, part: Path, pause: float) -> None:
    urls = [str(url) for url in (source.url, source.mirror) if url]
    reason = ""
    for attempt in range(ATTEMPTS):
        try:
            _continue(urls[attempt % len(urls)], part)
        except httpx.HTTPError as error:
            reason = f"{type(error).__name__}: {error}"
        size = part.stat().st_size if part.exists() else 0
        print(f"{source.file}: {size:,} of {source.bytes:,} bytes {reason}", file=sys.stderr)
        if size >= source.bytes:
            return
        time.sleep(pause)
    raise ValueError(f"{source.file}: not complete after {ATTEMPTS} attempts. {reason}")


def _continue(url: str, part: Path) -> None:
    start = part.stat().st_size if part.exists() else 0
    headers = {"Range": f"bytes={start}-"} if start else {}
    with httpx.stream("GET", url, headers=headers, follow_redirects=True, timeout=60) as response:
        response.raise_for_status()
        # 206 is the missing rest. With 200, the server sends the whole file again.
        with part.open(
            "ab" if response.status_code == httpx.codes.PARTIAL_CONTENT else "wb"
        ) as file:
            for piece in response.iter_bytes():
                file.write(piece)
