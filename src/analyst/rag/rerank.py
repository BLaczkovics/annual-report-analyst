"""Read a query and a passage together, and say how well they fit.

This is more exact than comparing two vectors, and too slow for every passage of a report. The
model is small and runs on the CPU, so the graphics card is left to the language model. Ollama has
no function for it.
"""

import threading
from collections.abc import Sequence
from typing import Any

import numpy as np
import onnxruntime
from tokenizers import Tokenizer

from analyst.config import Settings
from analyst.llm import Unavailable, keep, recorded, request_key

LONGEST = 512  # tokens of query and passage together; the model reads no more


class Reranker:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._loaded: tuple[Any, Any] | None = None
        self._loading = threading.Lock()

    def scores(self, query: str, texts: Sequence[str]) -> list[float]:
        """Return a number from 0 to 1 for each text.

        The last digits depend on the processor, and the order can depend on them. So the scores
        are recorded like the answers of the language model.
        """
        if not texts:
            return []
        request = {"reranker": self.settings.reranker.name, "query": query, "texts": list(texts)}
        path = self.settings.recordings / f"{request_key(request)}.json"
        if self.settings.mode == "replay":
            found: list[float] = recorded(path, query)["scores"]
            return found
        result = self._calculate(query, texts)
        if self.settings.mode == "record":
            keep(path, request, {"scores": result})
        return result

    def load(self) -> None:
        """Load the model, so that the first question does not have to wait for it."""
        with self._loading:
            if self._loaded:
                return
            folder = self.settings.reranker
            try:
                tokenizer = Tokenizer.from_file(str(folder / "tokenizer.json"))
                model = onnxruntime.InferenceSession(
                    str(folder / "model.onnx"), providers=["CPUExecutionProvider"]
                )
            except Exception as error:  # both libraries raise many kinds, for missing files too
                raise Unavailable(
                    f"No complete reranker in {folder}. Download it with: make reranker"
                ) from error
            tokenizer.enable_truncation(LONGEST)
            tokenizer.enable_padding()
            self._loaded = tokenizer, model

    def _calculate(self, query: str, texts: Sequence[str]) -> list[float]:
        self.load()
        assert self._loaded
        tokenizer, model = self._loaded
        pairs = tokenizer.encode_batch([(query, text) for text in texts])
        given = {
            "input_ids": np.array([pair.ids for pair in pairs]),
            "attention_mask": np.array([pair.attention_mask for pair in pairs]),
            "token_type_ids": np.array([pair.type_ids for pair in pairs]),
        }
        (raw,) = model.run(None, {field.name: given[field.name] for field in model.get_inputs()})
        return [float(value) for value in 1 / (1 + np.exp(-raw.ravel()))]
