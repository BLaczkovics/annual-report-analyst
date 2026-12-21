"""Replay mode answers the examples and the 20 evaluation questions without a model (PK-7)."""

import pytest

from analyst.config import Settings
from analyst.graph.build import Analyst
from analyst.llm import LLM
from analyst.rag.graph import Searcher
from analyst.rag.rerank import Reranker
from analyst.store import Store
from analyst.ui.start import EXAMPLES, RECORDED
from analyst.ui.turn import Turn
from evaluation.questions import load


def test_recorded_questions_are_the_examples_and_the_evaluation_questions() -> None:
    examples = [question for _, question in EXAMPLES]
    assert list(RECORDED) == examples + [question.question for question in load()]


@pytest.mark.req("PK-7")
@pytest.mark.parametrize("question", RECORDED)
def test_every_recorded_question_is_answered_without_a_model(question: str) -> None:
    settings = Settings(mode="replay", ollama_url="http://127.0.0.1:9")  # no server there
    llm, store = LLM(settings), Store(settings.database)
    analyst = Analyst(llm, store, Searcher(llm, Reranker(settings), store))
    answer = analyst.answer(question)["answer"]
    assert answer.text


@pytest.mark.req("PK-7")
def test_only_a_recorded_answer_is_called_recorded() -> None:
    assert Turn("q", seconds=2, is_finished=True).label == "Done in 2.0 s"
    recorded = Turn("q", seconds=2, is_finished=True, recorded=True)
    assert recorded.label == "Recorded answer, replayed in 2.0 s"
