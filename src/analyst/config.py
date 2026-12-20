"""All settings, read from the environment in one place."""

import os
from collections.abc import Mapping
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, PositiveFloat, PositiveInt

Mode = Literal["live", "record", "replay"]


class Settings(BaseModel):
    """Field names are explained by their environment variable, given as the alias."""

    model_config = ConfigDict(extra="ignore", frozen=True, validate_by_name=True)

    ollama_url: str = Field("http://localhost:11434", alias="OLLAMA_BASE_URL")
    mode: Mode = Field("live", alias="LLM_MODE")
    model: str = Field("qwen3:8b", alias="LLM_MODEL")
    embedding_model: str = Field("bge-m3:latest", alias="EMBEDDING_MODEL")
    context: PositiveInt = Field(8192, alias="LLM_CONTEXT")
    max_tokens: PositiveInt = Field(1024, alias="LLM_MAX_TOKENS")
    seed: int = Field(7, alias="LLM_SEED")
    timeout: PositiveFloat = Field(300, alias="LLM_TIMEOUT")
    database: Path = Field(Path("data/analyst.duckdb"), alias="ANALYST_DATABASE")
    reranker: Path = Field(Path("models/ms-marco-minilm-l6"), alias="RERANKER_PATH")
    recordings: Path = Field(Path("tests/recordings"), alias="LLM_RECORDINGS")

    @classmethod
    def from_env(cls, env: Mapping[str, str] = os.environ) -> "Settings":
        """Read the settings. An empty variable counts as not set, as Compose passes it on."""
        return cls.model_validate({name: value for name, value in env.items() if value})
