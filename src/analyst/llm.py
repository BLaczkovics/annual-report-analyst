"""The only place that talks to the language model.

Three modes share one call. `live` asks Ollama. `record` does the same and stores the response.
`replay` reads the stored response and needs no model. A response is stored under a hash of the
whole request, so after a change of prompt, model, schema or option it is not found any more.
"""

import hashlib
import json
import time
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, overload

import httpx
from pydantic import BaseModel, ValidationError

from analyst.config import Settings

Message = dict[str, str]

EMBEDDED_AT_ONCE = 32  # texts in one request, so that a long list shows progress and fits in memory


class LLMError(Exception):
    """The model gave no usable answer."""


class Unavailable(LLMError):
    """Ollama cannot be reached, or refused the request."""


class NotRecorded(LLMError):
    """Replay was asked for a request that was never recorded."""


@dataclass(frozen=True)
class Call:
    """One request to the model, as needed for the trace and the load test."""

    key: str
    text: str
    seconds: float  # as seen from here, waiting included; 0 when replayed
    first_token_seconds: float  # waiting, loading and reading the prompt; 0 when replayed
    model_seconds: float  # work on this request, as reported by Ollama: loading, reading, writing
    prompt_tokens: int
    output_tokens: int
    replayed: bool
    waiting_seconds: float = 0  # in the queue of Ollama, while it works for others
    reading_seconds: float = 0  # the prompt
    loading_seconds: float = 0  # the model into memory


class InvalidAnswer(LLMError):
    """The answer was cut off, or did not fit the schema twice in a row."""

    def __init__(self, message: str, calls: tuple[Call, ...] = ()) -> None:
        super().__init__(message)
        self.calls = calls  # they took time, although they gave nothing


@dataclass(frozen=True)
class ModelState:
    name: str
    installed: bool
    gpu_share: float | None  # 1.0 is completely on the GPU, 0.0 on the CPU, None is not loaded


@dataclass(frozen=True)
class Reply[T]:
    value: T
    calls: tuple[Call, ...]


class LLM:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._http = httpx.Client(base_url=settings.ollama_url, timeout=settings.timeout)

    @overload
    def complete(self, prompt: str) -> Reply[str]: ...
    @overload
    def complete[M: BaseModel](self, prompt: str, schema: type[M]) -> Reply[M]: ...
    def complete(self, prompt: str, schema: type[BaseModel] | None = None) -> Reply[Any]:
        """Answer the prompt, as text or as an object of the given class.

        An object is always validated here, whatever Ollama promises about `format`. If it does
        not fit, the model is told why and asked once more: with temperature 0 and a fixed seed,
        the same prompt would only give the same answer.
        """
        messages = [{"role": "user", "content": prompt}]
        first = self._call(messages, schema)
        if schema is None:
            return Reply(first.text, (first,))
        try:
            return Reply(schema.model_validate_json(first.text), (first,))
        except ValidationError as error:
            messages += [
                {"role": "assistant", "content": first.text},
                {"role": "user", "content": _correction(error)},
            ]
        try:
            second = self._call(messages, schema)
        except InvalidAnswer as error:
            raise InvalidAnswer(str(error), (first, *error.calls)) from error
        try:
            return Reply(schema.model_validate_json(second.text), (first, second))
        except ValidationError as error:
            raise InvalidAnswer(
                f"no valid {schema.__name__} after two attempts: {_reasons(error)}",
                (first, second),
            ) from error

    def states(self) -> tuple[ModelState, ...]:
        """Say for both models whether they are installed, and where they are loaded."""
        installed = {model["name"] for model in self._send("GET", "/api/tags")["models"]}
        loaded = {
            model["name"]: model["size_vram"] / model["size"]
            for model in self._send("GET", "/api/ps")["models"]
        }
        states = []
        for name in (self.settings.model, self.settings.embedding_model):
            has_tag = ":" in name.rsplit("/", 1)[-1]
            listed = name if has_tag else f"{name}:latest"  # as Ollama itself reads it
            states.append(ModelState(name, listed in installed, loaded.get(listed)))
        return tuple(states)

    def load(self) -> None:
        """Load both models, so that the first question does not have to wait for it.

        Reading a long text and writing two tokens makes the GPU driver compile all the code it
        needs. On a new machine this takes over a minute, later about three seconds.
        """
        options = {"num_ctx": self.settings.context, "num_predict": 2}
        request = {"model": self.settings.model, "prompt": "figure " * 600, "stream": False}
        self._send("POST", "/api/generate", request | {"options": options})
        self._send("POST", "/api/embed", {"model": self.settings.embedding_model, "input": "-"})

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        """Turn texts into vectors that are close if the meaning is close."""
        result: list[list[float]] = []
        for start in range(0, len(texts), EMBEDDED_AT_ONCE):
            part = list(texts[start : start + EMBEDDED_AT_ONCE])
            # Without this, Ollama silently ignores the end of a text that is too long.
            request = {"model": self.settings.embedding_model, "input": part, "truncate": False}
            path = self.settings.recordings / f"{request_key(request)}.json"
            if self.settings.mode == "replay":
                response = recorded(path, part[0])
            else:
                response = self._send("POST", "/api/embed", request)
                if self.settings.mode == "record":
                    keep(path, request, response)
            if len(response["embeddings"]) != len(part):
                raise InvalidAnswer(f"{len(part)} texts, {len(response['embeddings'])} vectors")
            result += response["embeddings"]
        return result

    def _call(self, messages: list[Message], schema: type[BaseModel] | None) -> Call:
        request: dict[str, Any] = {
            "model": self.settings.model,
            "messages": messages,
            "stream": False,
            "think": False,
            "options": {
                "temperature": 0,
                "seed": self.settings.seed,
                "num_ctx": self.settings.context,
                "num_predict": self.settings.max_tokens,
            },
        }
        if schema is not None:
            request["format"] = schema.model_json_schema()
        key = request_key(request)
        path = self.settings.recordings / f"{key}.json"

        if self.settings.mode == "replay":
            response, seconds = recorded(path, messages[0]["content"]), 0.0
        else:
            started = time.perf_counter()
            response = self._send("POST", "/api/chat", request)
            seconds = time.perf_counter() - started
            if self.settings.mode == "record":
                keep(path, request, response)

        loading, reading, writing = (
            response.get(part, 0) / 1e9
            for part in ("load_duration", "prompt_eval_duration", "eval_duration")
        )
        work = loading + reading + writing
        call = Call(
            key=key,
            text=response["message"]["content"],
            seconds=seconds,
            first_token_seconds=max(0.0, seconds - writing),
            model_seconds=work,
            prompt_tokens=response.get("prompt_eval_count", 0),
            output_tokens=response["eval_count"],
            replayed=self.settings.mode == "replay",
            # The total of Ollama begins when a request arrives, not when the work on it begins.
            waiting_seconds=max(0.0, response["total_duration"] / 1e9 - work),
            reading_seconds=reading,
            loading_seconds=loading,
        )
        if response["done_reason"] == "length":
            raise InvalidAnswer(f"answer cut off after {call.output_tokens} tokens", (call,))
        return call

    def _send(self, method: str, path: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
        url = self.settings.ollama_url
        try:
            response = self._http.request(method, path, json=body)
            response.raise_for_status()
        except httpx.HTTPStatusError as error:
            raise Unavailable(f"Ollama at {url} refused: {error.response.text}") from error
        except httpx.HTTPError as error:
            raise Unavailable(f"Ollama at {url} cannot be used: {error!r}") from error
        answer: dict[str, Any] = response.json()
        return answer


def request_key(request: dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps(request, sort_keys=True).encode()).hexdigest()[:16]


def keep(path: Path, request: dict[str, Any], response: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    recording = {"request": request, "response": response}
    path.write_text(json.dumps(recording, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def recorded(path: Path, text: str) -> dict[str, Any]:
    if not path.is_file():
        raise NotRecorded(
            f"no recording {path.name} for the prompt beginning {text[:80]!r}."
            " It was never recorded, or the prompt, model, schema or options have changed."
            " Record it again with LLM_MODE=record."
        )
    response: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))["response"]
    return response


def _reasons(error: ValidationError) -> str:
    return "; ".join(
        f"{'.'.join(str(part) for part in e['loc']) or 'answer'}: {e['msg']}"
        for e in error.errors()
    )


def _correction(error: ValidationError) -> str:
    return f"This does not fit the schema. {_reasons(error)}. Answer again with JSON only."
