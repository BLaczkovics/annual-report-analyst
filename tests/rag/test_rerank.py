"""The reranker reads question and passage together. Its scores are recorded like all models'."""

from pathlib import Path

import pytest

from analyst.config import Settings
from analyst.llm import LLM, NotRecorded, Unavailable
from analyst.rag.rerank import Reranker

TEXTS = [
    "The Board of Directors held seven meetings during the year.",
    "Operating profit decreased because refinery margins narrowed.",
]


@pytest.mark.req("MD-4")
def test_passage_that_answers_the_question_gets_the_higher_score(model: LLM) -> None:
    off, fitting = Reranker(model.settings).scores("Why did operating profit fall?", TEXTS)
    assert fitting > 0.5 > off
    assert all(0 <= score <= 1 for score in (off, fitting))


def test_unrecorded_request_is_an_error(tmp_path: Path) -> None:
    with pytest.raises(NotRecorded, match="never recorded"):
        Reranker(Settings(mode="replay", recordings=tmp_path)).scores("Why?", TEXTS)


def test_missing_model_is_named_with_what_to_do(tmp_path: Path) -> None:
    with pytest.raises(Unavailable, match="make reranker"):
        Reranker(Settings(reranker=tmp_path)).scores("Why?", TEXTS)


def test_nothing_to_rank_needs_no_model(tmp_path: Path) -> None:
    assert Reranker(Settings(reranker=tmp_path)).scores("Why?", []) == []
