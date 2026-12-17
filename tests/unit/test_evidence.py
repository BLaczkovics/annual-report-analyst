"""Stored proof says when, where and how it was produced."""

import json
import sys
from pathlib import Path

import pytest

from tools.evidence import record


@pytest.mark.req("PR-2")
def test_run_is_stored_with_its_circumstances(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("LLM_MODE", "replay")
    monkeypatch.setenv("SECRET_TOKEN", "do not store")
    command = [sys.executable, "-c", "print('answer')"]
    assert record("AC-01", command, ["UI-1", "GR-5"], {"model": "m"}, tmp_path) == 0

    assert (tmp_path / "AC-01" / "output.txt").read_text() == "answer\n"
    text = (tmp_path / "AC-01" / "run.json").read_text()
    run = json.loads(text)
    assert run["requirements"] == ["GR-5", "UI-1"]
    assert run["command"] == command
    assert run["exit_code"] == 0
    assert run["configuration"]["LLM_MODE"] == "replay"
    assert run["configuration"]["model"] == "m"
    assert {"date", "commit", "seconds"} <= run.keys()
    assert set(run["hardware"]) == {"cpu", "memory", "gpu"}
    assert "do not store" not in text


@pytest.mark.req("PR-2")
def test_failed_command_is_stored_as_failed(tmp_path: Path) -> None:
    command = [sys.executable, "-c", "import sys; print('why', file=sys.stderr); sys.exit(3)"]
    assert record("AC-02", command, [], {}, tmp_path) == 3
    assert json.loads((tmp_path / "AC-02" / "run.json").read_text())["exit_code"] == 3
    assert (tmp_path / "AC-02" / "output.txt").read_text() == "why\n"
