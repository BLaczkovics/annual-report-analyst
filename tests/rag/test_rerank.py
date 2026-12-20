"""The reranker reads question and passage together. Its scores are recorded like all models'."""

from pathlib import Path

import pytest

from analyst.config import Settings
from analyst.llm import LLM, NotRecorded, Unavailable
from analyst.rag.rerank import Reranker
from analyst.store import Store

DATABASE = Path(__file__).parents[2] / "data" / "analyst.duckdb"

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


@pytest.mark.parametrize("files", [["model.onnx"], ["model.onnx", "tokenizer.json"]])
def test_incomplete_download_is_named_too(tmp_path: Path, files: list[str]) -> None:
    for name in files:
        (tmp_path / name).write_bytes(b"not complete")
    with pytest.raises(Unavailable, match="make reranker"):
        Reranker(Settings(reranker=tmp_path)).load()


def test_nothing_to_rank_needs_no_model(tmp_path: Path) -> None:
    assert Reranker(Settings(reranker=tmp_path)).scores("Why?", []) == []


@pytest.mark.req("MD-4")
def test_the_model_itself_runs_without_a_graphics_card() -> None:
    """Not replayed: a wrong pair, mask or length would not show in a recording."""
    reranker = Reranker(Settings())
    if not (reranker.settings.reranker / "model.onnx").is_file():
        pytest.skip("needs the reranker: make reranker")
    question = "Why did operating profit fall?"
    off, fitting = reranker.scores(question, TEXTS)
    assert (off, fitting) == pytest.approx((0.0, 1.0), abs=0.1)
    long = TEXTS[1] + " The fire at the refinery was put out." * 300
    together = reranker.scores(question, [*TEXTS, long])
    assert together[:2] == pytest.approx([off, fitting], abs=0.1), "padding changes nothing"
    assert together[2] > 0.5, "what is too long is cut at the end"

    paks = "What does MVM say about extending the life of the Paks nuclear plant? 2025"
    ids = ["mvm-2025/commentary/224/1", "mvm-2025/commentary/248/0"]
    found = Store(DATABASE).search("MVM", [2025], [1.0] + [0.0] * 1023)
    texts = [f"{p.section}\n{p.text}" for p in found if p.id in ids]
    assert len(texts) == 2
    assert min(reranker.scores(paks, texts)) > 0.5, "the answer stands after 128 tokens"


def test_scores_are_recorded_for_replay(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(Reranker, "_calculate", lambda self, query, texts: [0.25, 0.75])
    recorded = Reranker(Settings(mode="record", recordings=tmp_path)).scores("Why?", TEXTS)
    monkeypatch.undo()
    replay = Settings(mode="replay", recordings=tmp_path)
    assert Reranker(replay).scores("Why?", TEXTS) == recorded == [0.25, 0.75]
    other = replay.model_copy(update={"reranker": tmp_path / "another"})
    with pytest.raises(NotRecorded):
        Reranker(other).scores("Why?", TEXTS)
