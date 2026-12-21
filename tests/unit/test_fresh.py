"""The start from a fresh clone uses the command that the guide gives."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

from tools.fresh import ASK, BUILDER, MODES, build, main, stop
from tools.repo import ROOT

GUIDE = Path(__file__).parents[2] / "docs" / "user-guide.md"


@pytest.mark.req("PK-7")
def test_each_start_is_the_one_in_the_guide() -> None:
    text = GUIDE.read_text("utf-8")
    for command, service in MODES.values():
        written = " ".join(part for part in command if part != "--detach")
        assert f"`{written}`" in text
        assert command[-1] == service


def test_unknown_mode_shows_how_to_use_it(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["gpu"]) == 2
    assert "python -m tools.fresh replay BRANCH" in capsys.readouterr().out


@pytest.mark.req("PK-7")
def test_service_in_a_profile_is_stopped_too() -> None:
    """docker compose down leaves a service of a profile running."""
    assert stop("replay") == ["docker", "compose", "--profile", "replay", "down"]


@pytest.mark.req("PK-7")
def test_what_is_printed_is_the_answer_not_a_step() -> None:
    env = os.environ | {"LLM_MODE": "replay", "OLLAMA_BASE_URL": "http://127.0.0.1:9"}
    found = subprocess.run(
        [sys.executable, "-c", ASK], cwd=ROOT, env=env, capture_output=True, text=True, check=True
    ).stdout
    assert "Answer: MOL's total assets in 2025 were HUF 8,193,438 million" in found
    assert "Status: Recorded answer" in found


@pytest.mark.req("PK-7")
def test_build_has_no_cache_at_all() -> None:
    """--no-cache keeps the cache mounts, so packages would not be downloaded: an empty builder."""
    assert build("replay") == ["docker", "compose", "build", "--builder", BUILDER, "replay"]
    assert BUILDER != "default"
