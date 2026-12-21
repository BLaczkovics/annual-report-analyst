"""The start from a fresh clone uses the command that the guide gives."""

from pathlib import Path

import pytest

from tools.fresh import MODES, main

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
