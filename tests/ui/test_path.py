"""The picture of the way a question took through the agent."""

import re
from itertools import pairwise
from typing import Any

import pytest
from streamlit.testing.v1 import AppTest

from analyst.config import Settings
from analyst.graph.build import Analyst
from analyst.llm import LLM
from analyst.store import Store
from analyst.ui.start import RECORDED
from analyst.ui.turn import Turn
from tests.ui.test_answers import ASSETS, NET_DEBT, REASON, ask, stop_after
from tests.ui.test_app import open_page

SETTINGS = Settings(mode="replay")


@pytest.fixture
def page(monkeypatch: pytest.MonkeyPatch) -> AppTest:
    return open_page(monkeypatch, "replay")


def analyst() -> Analyst:
    return Analyst(LLM(SETTINGS), Store(SETTINGS.database))


def drawn(status: Any) -> str:
    (chart,) = status.get("graphviz_chart")
    return str(chart.proto.spec)


def words(status: Any) -> str:
    return str(status.caption[0].value)


@pytest.mark.req("UI-2")
@pytest.mark.parametrize("question", [*RECORDED, "test"])
def test_every_way_taken_is_one_of_the_graph(question: str) -> None:
    turn, agent = Turn(question), analyst()
    assert list(turn.run(agent))
    assert not turn.error
    ways = {(edge.source, edge.target) for edge in agent.picture().edges}
    assert set(pairwise(turn.path)) <= ways
    assert (turn.path[0], turn.path[-1]) == ("__start__", "__end__")


@pytest.mark.req("UI-2")
def test_finished_question_shows_its_way_in_the_graph_that_runs(page: AppTest) -> None:
    (status,) = ask(page, NET_DEBT).status
    picture = drawn(status)
    for node in analyst().picture().nodes:
        assert f'"{node}" [label=' in picture
    assert re.search(r'"facts" -> "facts" \[.*penwidth=2.5.*label=" 2 times"', picture)
    assert re.search(r'"plan" -> "facts" \[.*penwidth=2.5(?!.*times)', picture)
    assert re.search(r'"plan" -> "research" \[.*penwidth=0.8', picture)
    way = "question → plan → facts (3 times) → calculate → synthesise → verify → answer"
    assert way in words(status)


@pytest.mark.req("UI-2")
def test_steps_inside_a_search_are_not_in_the_picture(page: AppTest) -> None:
    (status,) = ask(page, REASON).status
    assert "research" in words(status)
    assert "rerank" not in drawn(status) + words(status)


@pytest.mark.req("UI-2")
def test_refused_question_goes_from_the_plan_to_the_answer(page: AppTest) -> None:
    (status,) = ask(page, "test").status
    assert "question → plan → answer" in words(status)


@pytest.mark.req("UI-2")
@pytest.mark.parametrize("error", [None, RuntimeError("database gone")])
def test_question_that_was_stopped_shows_how_far_it_came(
    page: AppTest, monkeypatch: pytest.MonkeyPatch, error: Exception | None
) -> None:
    with monkeypatch.context() as patch:
        stop_after(patch, 3, error)
        ask(page, NET_DEBT)
    ask(page, ASSETS)
    assert "question → plan → facts, stopped there" in words(page.status[0])
    assert drawn(page.status[0])


@pytest.mark.req("UI-2")
def test_error_before_the_first_step_has_no_picture(
    page: AppTest, monkeypatch: pytest.MonkeyPatch
) -> None:
    stop_after(monkeypatch, 0, RuntimeError("no database"))
    (status,) = ask(page, ASSETS).status
    assert not status.get("graphviz_chart")


@pytest.mark.req("UI-2")
def test_same_question_can_be_asked_twice(page: AppTest) -> None:
    ask(page, ASSETS)
    first, second = ask(page, ASSETS).status
    assert drawn(first) == drawn(second)
