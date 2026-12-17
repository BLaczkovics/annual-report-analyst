"""Gives tests the language model, and writes what each test showed to .build/tests.json."""

import json
import os
from pathlib import Path

import pytest

from analyst.config import Settings
from analyst.llm import LLM

RESULTS = Path(__file__).parents[1] / ".build" / "tests.json"
_requirements: dict[str, list[str]] = {}
_outcomes: dict[str, str] = {}


@pytest.fixture
def model() -> LLM:
    """The real model, answering from tests/recordings unless LLM_MODE says otherwise."""
    return LLM(Settings.from_env({"LLM_MODE": "replay"} | dict(os.environ)))


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    for item in items:
        ids = [str(i) for mark in item.iter_markers("req") for i in mark.args]
        _requirements[item.nodeid] = sorted(set(ids))


def pytest_runtest_logreport(report: pytest.TestReport) -> None:
    """Keep the worst outcome of set-up, test and clean-up."""
    if report.failed:
        _outcomes[report.nodeid] = "failed"
    elif report.skipped or report.when == "call":
        _outcomes.setdefault(report.nodeid, report.outcome)


def pytest_sessionfinish(session: pytest.Session) -> None:
    option = session.config.option
    everything = session.config.args_source is pytest.Config.ArgsSource.TESTPATHS
    tests = [
        {"name": name, "requirements": ids, "outcome": _outcomes.get(name, "not run")}
        for name, ids in sorted(_requirements.items())
    ]
    selected = bool(option.keyword or option.markexpr or option.collectonly or option.lf)
    results = {"complete": everything and not selected, "tests": tests}
    RESULTS.parent.mkdir(exist_ok=True)
    RESULTS.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
