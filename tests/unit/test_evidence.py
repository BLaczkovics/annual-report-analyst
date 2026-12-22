"""Stored proof says when, where and how it was produced."""

import json
import sys
from pathlib import Path

import pytest

from tools.evidence import CRASH, hardware, parse, record
from tools.repo import ROOT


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
    assert run["command"][1:] == command[1:]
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


@pytest.mark.req("PR-2")
def test_options_may_follow_the_case_name() -> None:
    """They used to be taken as the beginning of the command."""
    line = "T02 --req CO-1 --req CO-4 --config a=b=c --output files.txt -- tool --req X -- y"
    args = parse(line.split())
    assert (args.case, args.req, args.output) == ("T02", ["CO-1", "CO-4"], "files.txt")
    assert args.config == {"a": "b=c"}
    assert args.command == ["tool", "--req", "X", "--", "y"]


def test_missing_command_is_an_error(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit):
        parse(["T02", "--req", "CO-1"])
    assert "no command given" in capsys.readouterr().err


@pytest.mark.req("PR-2")
def test_folders_of_the_person_who_ran_it_are_not_stored(tmp_path: Path) -> None:
    code = f"print({str(ROOT / 'src')!r}, {str(Path.home() / 'other')!r})"
    record("AC-03", [sys.executable, "-c", code], [], {}, tmp_path)
    assert (tmp_path / "AC-03" / "output.txt").read_text() == "./src ~/other\n"
    assert str(Path.home()) not in (tmp_path / "AC-03" / "run.json").read_text()


@pytest.mark.req("PR-2")
def test_hardware_is_unknown_where_linux_does_not_say_it(monkeypatch: pytest.MonkeyPatch) -> None:
    """On macOS, the command ran and then nothing was stored."""

    def missing(self: Path, *args: object, **kwargs: object) -> str:
        raise FileNotFoundError(self)

    monkeypatch.setattr(Path, "read_text", missing)
    assert hardware()["memory"] == "unknown"


@pytest.mark.req("PR-2")
def test_crash_that_the_command_hides_is_a_failed_run(tmp_path: Path) -> None:
    """The last command of a loop ended well, and the crash before it was stored as a success."""
    command = ["sh", "-c", f"{sys.executable} -c 'raise ValueError'; echo done"]
    assert record("AC-07", command, ["RAG-1"], {}, tmp_path) == 1
    assert json.loads((tmp_path / "AC-07" / "run.json").read_text())["exit_code"] == 1


@pytest.mark.req("PR-2")
def test_no_stored_proof_is_empty_or_a_crash() -> None:
    """A command that had lost its purpose printed nothing, and ended well."""
    root = Path(__file__).parents[2] / "docs" / "evidence"
    for path in root.glob("*/run.json"):
        run = json.loads(path.read_text(encoding="utf-8"))
        assert (path.parent / run["output"]).stat().st_size > 20, path
    texts = [path for path in root.glob("*/*") if path.suffix in (".md", ".txt")]
    assert len(texts) > 40
    assert [str(p) for p in texts if CRASH in p.read_text(encoding="utf-8")] == []
