"""The start from a fresh clone uses the command that the guide gives."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

from tools.fresh import ASK, BUILDER, MODES, SOURCE, build, main, settings, stop
from tools.repo import ROOT

GUIDE = Path(__file__).parents[2] / "docs" / "user-guide.md"


@pytest.mark.req("PK-6", "PK-7")
@pytest.mark.parametrize("name", ["README.md", "docs/user-guide.md"])
def test_each_start_is_the_one_in_the_documents(name: str) -> None:
    text = (ROOT / name).read_text("utf-8")
    for commands, service in MODES.values():
        for command in commands:
            assert f"`{' '.join(part for part in command if part != '--detach')}`" in text
        assert commands[-1][:3] == ["docker", "compose", "up"]
        assert service == ("replay" if "replay" in commands[-1] else "app")


@pytest.mark.req("PK-6")
def test_clone_comes_from_where_the_readme_says() -> None:
    assert f"git clone {SOURCE}\n" in (ROOT / "README.md").read_text("utf-8")


@pytest.mark.req("PK-6")
def test_all_three_ways_are_known_and_only_one_copies_the_settings_of_the_card() -> None:
    copy = ["cp", "docker/gpu.env", ".env"]
    assert {mode: copy in commands for mode, (commands, _) in MODES.items()} == {
        "replay": False,
        "cpu": False,
        "gpu": True,
    }


@pytest.mark.req("PK-6")
def test_settings_of_this_machine_do_not_reach_the_clone(monkeypatch: pytest.MonkeyPatch) -> None:
    """Someone new has none of them, so a test that used them would prove nothing."""
    for name in ("COMPOSE_FILE", "LLM_MODE", "OLLAMA_BASE_URL", "APP_PORT", "REPLAY_PORT"):
        monkeypatch.setenv(name, "mine")
    assert "mine" not in settings().values()
    assert settings()["PATH"] == os.environ["PATH"]


def test_unknown_mode_shows_how_to_use_it(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["tpu", "main"]) == 2
    assert "python -m tools.fresh replay|cpu|gpu BRANCH" in capsys.readouterr().out


@pytest.mark.req("PK-7")
def test_service_in_a_profile_is_stopped_too() -> None:
    """docker compose down leaves a service of a profile running. The models go too: 6.4 GB."""
    assert stop() == ["docker", "compose", "--profile", "replay", "down", "--volumes"]


@pytest.mark.req("PK-7")
def test_what_is_printed_is_the_answer_not_a_step() -> None:
    env = os.environ | {"LLM_MODE": "replay", "OLLAMA_BASE_URL": "http://127.0.0.1:9"}
    found = subprocess.run(
        [sys.executable, "-c", ASK], cwd=ROOT, env=env, capture_output=True, text=True, check=True
    ).stdout
    assert "Answer: MOL's total assets in 2025 were HUF 8,193,438 million" in found
    assert "Status: Recorded answer" in found


@pytest.mark.req("PK-6")
def test_refusal_is_no_first_answer() -> None:
    """The model may fail to plan, and the app then says so in a normal answer."""
    broken = ASK.replace("page.chat_message[1].markdown[steps].value", '"I could not make a plan."')
    assert broken != ASK
    env = os.environ | {"LLM_MODE": "replay"}
    result = subprocess.run(
        [sys.executable, "-c", broken], cwd=ROOT, env=env, capture_output=True, text=True
    )
    assert result.returncode == 1
    assert "not the expected answer" in result.stderr


@pytest.mark.req("PK-6")
def test_leftovers_of_another_run_stop_it_and_are_not_touched(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """They may belong to a run that is still going on, or hold models from the last one."""
    asked: list[list[str]] = []

    def answer(command: list[str], **_: object) -> subprocess.CompletedProcess[str]:
        asked.append(command)
        return subprocess.CompletedProcess(command, 0, "fresh_models\n", "")

    monkeypatch.setattr(subprocess, "run", answer)
    monkeypatch.setattr("time.sleep", lambda seconds: None)
    with pytest.raises(SystemExit, match="fresh_models"):
        main(["replay", "main"])
    assert not [command for command in asked if {"down", "rm", "clone"} & set(command)]


@pytest.mark.req("PK-7")
def test_build_has_no_cache_at_all() -> None:
    """--no-cache keeps the cache mounts, so packages would not be downloaded: an empty builder."""
    assert build("replay") == ["docker", "compose", "build", "--builder", BUILDER, "replay"]
    assert BUILDER != "default"
