"""The reranker is downloaded once, at a fixed version, and is part of the image."""

import re
from pathlib import Path

import pytest

from analyst.config import Settings

ROOT = Path(__file__).parents[2]
DOCKERFILE = (ROOT / "Dockerfile").read_text(encoding="utf-8")


@pytest.mark.req("MD-4", "PK-3")
def test_every_download_has_a_fixed_version_and_a_checksum() -> None:
    downloads = re.findall(r"^ADD (.+?) (https://\S+|\$\S+) ", DOCKERFILE, re.MULTILINE)
    assert len(downloads) == 2, "the model and its tokenizer"
    assert all(re.search(r"--checksum=sha256:[0-9a-f]{64}", flags) for flags, _ in downloads)
    assert re.search(r"huggingface\.co/\S+/resolve/[0-9a-f]{40}", DOCKERFILE)


@pytest.mark.req("MD-4")
def test_app_and_make_put_it_where_the_settings_look() -> None:
    folder = Settings().reranker.as_posix()
    app = DOCKERFILE.split("FROM base AS app")[1]
    assert f"COPY --from=reranker / ./{folder}/" in app
    assert f"dest={folder}" in (ROOT / "Makefile").read_text(encoding="utf-8")
