"""What the page can follow while a question is answered."""

import pytest

from analyst.config import Settings
from analyst.graph.build import Analyst
from analyst.llm import LLM
from analyst.store import Store

QUESTION = "How did MVM's revenue change in 2025, and what does management give as the reason?"


@pytest.mark.req("UI-2")
def test_every_step_is_announced_and_then_reported(model: LLM) -> None:
    analyst = Analyst(model, Store(Settings().database))
    open_: list[str] = []
    done = []
    for event in analyst.watch(QUESTION):
        if event.seconds is None:
            open_.append(event.node)
            continue
        assert open_.pop() == event.node, "a step ends before the one around it"
        assert event.seconds >= 0
        assert event.state
        done.append((event.node, event.inside))
    assert not open_
    inside = [node for node, is_inside in done if is_inside]
    assert inside == ["rewrite", "retrieve", "rerank", "grade"]
    assert [node for node, is_inside in done if not is_inside] == [
        node for node, _ in analyst.stream(QUESTION)
    ]
