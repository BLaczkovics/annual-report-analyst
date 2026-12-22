"""The model is reached in one way, and tests run without it."""

import json
import threading
import time
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Literal

import pytest
from pydantic import BaseModel, ValidationError

from analyst.config import Settings
from analyst.llm import LLM, Call, InvalidAnswer, ModelState, NotRecorded, Unavailable

GOOD = '{"company": "MOL", "year": 2025}'
WRONG_COMPANY = '{"company": "OMV", "year": 2025}'


class Step(BaseModel):
    company: Literal["MOL", "MVM"]
    year: int


class StandIn:
    """Answers like Ollama, with the texts it was given, and keeps the requests."""

    def __init__(self) -> None:
        self.texts: list[str] = []
        self.vectors: list[list[float]] = []
        self.requests: list[dict[str, Any]] = []
        self.done_reason = "stop"
        self.writing_seconds = 0.0
        self.times: dict[str, float] = {}
        self.delay = 0.0
        self.models: dict[str, list[dict[str, Any]]] = {"/api/tags": [], "/api/ps": []}
        self.status = 200
        stand_in = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self) -> None:
                body = self.rfile.read(int(self.headers["Content-Length"]))
                stand_in.requests.append({"path": self.path, **json.loads(body)})
                time.sleep(stand_in.delay)
                self.send_response(stand_in.status)
                self.end_headers()
                self.wfile.write(json.dumps(stand_in.answer()).encode())

            def do_GET(self) -> None:
                self.send_response(200)
                self.end_headers()
                self.wfile.write(json.dumps({"models": stand_in.models[self.path]}).encode())

            def log_message(self, *args: Any) -> None:
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_port}"

    def answer(self) -> dict[str, Any]:
        if self.status != 200:
            return {"error": "model not found"}
        if self.requests[-1]["path"] == "/api/embed" and self.vectors:
            return {"embeddings": self.vectors[: len(self.requests[-1]["input"])]}
        return {
            "message": {"role": "assistant", "content": self.texts.pop(0)},
            "done_reason": self.done_reason,
            "total_duration": 2_500_000_000,
            "prompt_eval_duration": (2.5 - self.writing_seconds) * 1e9,
            "eval_duration": self.writing_seconds * 1e9,
            "prompt_eval_count": 40,
            "eval_count": 12,
        } | self.times


@pytest.fixture
def ollama() -> Iterator[StandIn]:
    stand_in = StandIn()
    thread = threading.Thread(target=stand_in.server.serve_forever, args=(0.01,))
    thread.start()
    yield stand_in
    stand_in.server.shutdown()
    thread.join()
    stand_in.server.server_close()


def llm(mode: str, folder: Path, url: str = "http://127.0.0.1:9", **changes: Any) -> LLM:
    """Port 9 has no server, so anything that reaches for the network fails."""
    return LLM(
        Settings.model_validate(
            {"mode": mode, "ollama_url": url, "recordings": folder, "timeout": 5} | changes
        )
    )


@pytest.mark.req("WW-2")
def test_replay_returns_the_recorded_answer_without_a_model(
    ollama: StandIn, tmp_path: Path
) -> None:
    ollama.texts = ["Hello.", GOOD]
    recorder = llm("record", tmp_path, ollama.url)
    text, step = recorder.complete("Greet."), recorder.complete("Plan.", Step)

    player = llm("replay", tmp_path)
    assert player.complete("Greet.").value == text.value == "Hello."
    assert player.complete("Plan.", Step).value == step.value == Step(company="MOL", year=2025)
    assert len(ollama.requests) == 2
    (call,) = player.complete("Greet.").calls
    assert call.replayed
    assert (call.seconds, call.model_seconds) == (0, 2.5)


@pytest.mark.req("WW-2")
@pytest.mark.parametrize(
    "change", [{"model": "other:8b"}, {"context": 4096}, {"seed": 8}, {"max_tokens": 99}]
)
def test_changed_setting_is_not_answered_from_an_old_recording(
    ollama: StandIn, tmp_path: Path, change: dict[str, Any]
) -> None:
    ollama.texts = ["Hello."]
    llm("record", tmp_path, ollama.url).complete("Greet.")
    with pytest.raises(NotRecorded):
        llm("replay", tmp_path, **change).complete("Greet.")


@pytest.mark.req("WW-2")
def test_changed_prompt_or_schema_fails_loudly(ollama: StandIn, tmp_path: Path) -> None:
    class Other(BaseModel):
        company: str
        year: int

    ollama.texts = [GOOD]
    llm("record", tmp_path, ollama.url).complete("Plan.", Step)
    player = llm("replay", tmp_path)
    with pytest.raises(NotRecorded, match=r"beginning 'Plan!'.*LLM_MODE=record"):
        player.complete("Plan!", Step)
    with pytest.raises(NotRecorded):
        player.complete("Plan.", Other)


@pytest.mark.req("WW-2")
def test_invalid_answer_is_retried_once_with_the_reason(ollama: StandIn, tmp_path: Path) -> None:
    ollama.texts = [WRONG_COMPANY, GOOD]
    reply = llm("record", tmp_path, ollama.url).complete("Plan.", Step)
    assert reply.value.company == "MOL"
    assert len(reply.calls) == 2

    second = ollama.requests[1]["messages"]
    assert [m["role"] for m in second] == ["user", "assistant", "user"]
    assert second[1]["content"] == WRONG_COMPANY
    assert "company: Input should be 'MOL' or 'MVM'" in second[2]["content"]
    assert llm("replay", tmp_path).complete("Plan.", Step).value == reply.value


@pytest.mark.req("WW-2")
@pytest.mark.parametrize("bad", [WRONG_COMPANY, "The company is MOL.", ""])
def test_second_invalid_answer_is_reported(ollama: StandIn, tmp_path: Path, bad: str) -> None:
    ollama.texts = [bad, bad, GOOD]
    with pytest.raises(InvalidAnswer, match="no valid Step after two attempts"):
        llm("live", tmp_path, ollama.url).complete("Plan.", Step)
    assert len(ollama.requests) == 2


def test_cut_off_answer_is_reported(ollama: StandIn, tmp_path: Path) -> None:
    ollama.texts, ollama.done_reason = ["The margin fell bec"], "length"
    with pytest.raises(InvalidAnswer, match="cut off after 12 tokens") as error:
        llm("live", tmp_path, ollama.url).complete("Explain.")
    assert [call.output_tokens for call in error.value.calls] == [12], "its time is counted"


def test_time_counts_if_only_the_second_answer_is_cut_off(
    ollama: StandIn, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ollama.texts = [WRONG_COMPANY]
    client = llm("live", tmp_path, ollama.url)
    call = client._call

    def cut_off_later(*args: Any) -> Call:
        if len(ollama.requests) == 1:
            ollama.texts, ollama.done_reason = ['{"company": "M'], "length"
        return call(*args)

    monkeypatch.setattr(client, "_call", cut_off_later)
    with pytest.raises(InvalidAnswer, match="cut off") as error:
        client.complete("Plan.", Step)
    assert len(error.value.calls) == 2


def test_missing_model_and_missing_server_are_told_apart(ollama: StandIn, tmp_path: Path) -> None:
    ollama.status = 404
    with pytest.raises(Unavailable, match=r"refused: .*model not found"):
        llm("live", tmp_path, ollama.url).complete("Greet.")
    with pytest.raises(Unavailable, match="cannot be used"):
        llm("live", tmp_path).complete("Greet.")


def test_time_to_the_first_token_leaves_out_the_writing(ollama: StandIn, tmp_path: Path) -> None:
    ollama.texts, ollama.delay, ollama.writing_seconds = ["Hello."], 0.1, 0.06
    (call,) = llm("live", tmp_path, ollama.url).complete("Greet.").calls
    assert call.seconds >= 0.1
    assert call.first_token_seconds == pytest.approx(call.seconds - 0.06)


@pytest.mark.req("LT-3")
def test_waiting_for_other_questions_is_no_work_of_the_model(
    ollama: StandIn, tmp_path: Path
) -> None:
    """Measured on 22 December: the total that Ollama gives includes the time in its queue."""
    ollama.texts, ollama.delay = ["Hello."], 0.01
    ollama.times = {"load_duration": 1e8, "prompt_eval_duration": 4e8, "eval_duration": 5e8}
    (call,) = llm("live", tmp_path, ollama.url).complete("Greet.").calls
    assert call.model_seconds == pytest.approx(1.0)
    assert call.waiting_seconds == pytest.approx(1.5), "2.5 s in all"


@pytest.mark.req("MD-3")
def test_states_tell_missing_loaded_and_partly_loaded_models_apart(
    ollama: StandIn, tmp_path: Path
) -> None:
    client = llm("live", tmp_path, ollama.url, model="a:8b", embedding_model="b:latest")
    assert client.states() == (ModelState("a:8b", False, None), ModelState("b:latest", False, None))
    ollama.models["/api/tags"] = [{"name": "a:8b"}, {"name": "b:latest"}]
    ollama.models["/api/ps"] = [{"name": "a:8b", "size": 4, "size_vram": 3}]
    assert client.states() == (ModelState("a:8b", True, 0.75), ModelState("b:latest", True, None))


def test_model_named_without_its_tag_is_found(ollama: StandIn, tmp_path: Path) -> None:
    """Ollama itself reads a short name as the latest one, and lists it with the tag."""
    client = llm("live", tmp_path, ollama.url, model="a", embedding_model="b")
    ollama.models["/api/tags"] = [{"name": "a:latest"}, {"name": "b:latest"}]
    ollama.models["/api/ps"] = [{"name": "a:latest", "size": 4, "size_vram": 4}]
    assert client.states() == (ModelState("a", True, 1.0), ModelState("b", True, None))


def test_loading_already_reads_and_writes_text(ollama: StandIn, tmp_path: Path) -> None:
    """Otherwise the first question would wait for the GPU code to be compiled."""
    ollama.texts = ["", ""]
    llm("live", tmp_path, ollama.url, context=4096).load()
    chat, embedding = ollama.requests
    assert chat["path"] == "/api/generate"
    assert chat["options"] == {"num_ctx": 4096, "num_predict": 2}
    assert len(chat["prompt"].split()) > 500
    assert embedding["path"] == "/api/embed"


def test_request_is_pinned(ollama: StandIn, tmp_path: Path) -> None:
    ollama.texts = [GOOD]
    llm("live", tmp_path, ollama.url, seed=3, context=4096).complete("Plan.", Step)
    (request,) = ollama.requests
    assert request["path"] == "/api/chat"
    assert request["think"] is False
    assert request["format"] == Step.model_json_schema()
    expected = {"temperature": 0, "seed": 3, "num_ctx": 4096, "num_predict": 1024}
    assert request["options"] == expected


@pytest.mark.req("ING-8")
def test_texts_become_vectors_in_parts_and_in_order(ollama: StandIn, tmp_path: Path) -> None:
    ollama.vectors = [[float(n), 1.0] for n in range(32)]
    found = llm("live", tmp_path, ollama.url).embed([f"passage {n}" for n in range(40)])
    assert found == ollama.vectors + ollama.vectors[:8]
    assert [len(request["input"]) for request in ollama.requests] == [32, 8]
    assert all(request["truncate"] is False for request in ollama.requests), "an error, not a cut"


@pytest.mark.req("ING-8", "WW-2")
def test_vectors_are_recorded_and_replayed(ollama: StandIn, tmp_path: Path) -> None:
    ollama.vectors = [[0.5, 0.25]]
    assert llm("record", tmp_path, ollama.url).embed(["net debt"]) == [[0.5, 0.25]]
    assert llm("replay", tmp_path).embed(["net debt"]) == [[0.5, 0.25]]
    with pytest.raises(NotRecorded, match="gross debt"):
        llm("replay", tmp_path).embed(["gross debt"])


@pytest.mark.req("ING-8")
def test_missing_vector_is_an_error(ollama: StandIn, tmp_path: Path) -> None:
    ollama.vectors = [[0.5, 0.25]]
    with pytest.raises(InvalidAnswer, match="2 texts, 1 vectors"):
        llm("live", tmp_path, ollama.url).embed(["one", "two"])


def test_live_mode_stores_nothing(ollama: StandIn, tmp_path: Path) -> None:
    ollama.texts = ["Hello."]
    llm("live", tmp_path, ollama.url).complete("Greet.")
    assert list(tmp_path.iterdir()) == []


def test_settings_come_from_the_environment() -> None:
    env = {"LLM_MODE": "replay", "LLM_CONTEXT": "4096", "LLM_MODEL": "", "HOME": "/x"}
    settings = Settings.from_env(env)
    assert (settings.mode, settings.context) == ("replay", 4096)
    assert settings.model == Settings().model, "an empty variable counts as not set"
    with pytest.raises(ValidationError, match="LLM_MODE"):
        Settings.from_env({"LLM_MODE": "offline"})


@pytest.mark.req("WW-2")
def test_real_model_answers_in_text(model: LLM) -> None:
    reply = model.complete("What is an operating margin? Answer in one sentence.")
    assert "revenue" in reply.value.lower()
    assert reply.calls[0].output_tokens > 0


@pytest.mark.req("WW-2")
def test_real_model_answers_as_an_object(model: LLM) -> None:
    question = "Which company and which year is this about? How did MVM do in 2024?"
    reply = model.complete(question, Step)
    assert reply.value == Step(company="MVM", year=2024)
