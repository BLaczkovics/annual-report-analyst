"""A download is complete only with the right length and checksum."""

import hashlib
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from ingest.download import fetch
from ingest.manifest import Source

pytestmark = pytest.mark.req("CO-1")

CONTENT = bytes(range(256)) * 40


class Server(ThreadingHTTPServer):
    """Sends at most `most` bytes for each request, and then closes the connection."""

    most = len(CONTENT)
    starts: list[int]


class Handler(BaseHTTPRequestHandler):
    server: Server

    def do_GET(self) -> None:
        start = int(self.headers.get("Range", "bytes=0-")[6:-1])
        self.server.starts.append(start)
        self.send_response(206 if start else 200)
        self.send_header("Content-Length", str(len(CONTENT) - start))
        self.end_headers()
        self.wfile.write(CONTENT[start : start + self.server.most])

    def log_message(self, *args: object) -> None:
        pass


@pytest.fixture
def server() -> Iterator[Server]:
    server = Server(("127.0.0.1", 0), Handler)
    server.starts = []
    thread = threading.Thread(target=server.serve_forever, args=(0.01,))
    thread.start()
    yield server
    server.shutdown()
    thread.join()
    server.server_close()


def source(server: Server, content: bytes = CONTENT) -> Source:
    return Source.model_validate(
        {
            "file": "report.pdf",
            "url": f"http://127.0.0.1:{server.server_port}/report.pdf",
            "sha256": hashlib.sha256(content).hexdigest(),
            "bytes": len(content),
        }
    )


def test_interrupted_download_continues(server: Server, tmp_path: Path) -> None:
    server.most = 6000
    assert fetch(source(server), tmp_path / "raw", pause=0).read_bytes() == CONTENT
    assert server.starts == [0, 6000]
    assert [file.name for file in (tmp_path / "raw").iterdir()] == ["report.pdf"]


def test_file_that_is_there_is_not_downloaded_again(server: Server, tmp_path: Path) -> None:
    (tmp_path / "report.pdf").write_bytes(CONTENT)
    fetch(source(server), tmp_path)
    assert server.starts == []


def test_other_content_is_reported_and_not_replaced(server: Server, tmp_path: Path) -> None:
    other = CONTENT[:-1] + b"x"
    (tmp_path / "report.pdf").write_bytes(other)
    with pytest.raises(ValueError, match="checksum differs"):
        fetch(source(server), tmp_path)
    assert (tmp_path / "report.pdf").read_bytes() == other


def test_server_that_never_sends_everything(server: Server, tmp_path: Path) -> None:
    server.most = 10
    with pytest.raises(ValueError, match="not complete after 10 attempts"):
        fetch(source(server), tmp_path, pause=0)
    assert not (tmp_path / "report.pdf").exists()
