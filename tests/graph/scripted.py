"""A language model that writes what a test tells it to."""

from collections.abc import Iterable, Mapping, Sequence

from pydantic import BaseModel

from analyst.config import Settings
from analyst.llm import LLM, Call, InvalidAnswer, Reply
from analyst.plans import Draft


class Scripted(LLM):
    """Plans what it is given, and writes the choice and the readings it was told to."""

    def __init__(
        self,
        plan: Draft | None,
        choice: Mapping[str, object] | None = None,
        readings: Iterable[Mapping[str, object]] = (),
        formulas: Iterable[Mapping[str, object]] = (),
    ) -> None:
        super().__init__(Settings(ollama_url="http://127.0.0.1:9"))
        self.plan, self.choice, self.readings = plan, choice or {}, iter(readings)
        self.formulas = iter(formulas)
        self.prompts: list[str] = []  # without those of the planning

    def complete(self, prompt: str, schema: type | None = None) -> Reply:  # type: ignore[type-arg]
        call = Call("", "", 0, 0, 1.5, 0, 0, replayed=True)
        assert schema is not None and issubclass(schema, BaseModel)
        if schema.__name__ == "Draft":
            if self.plan is None:  # a model that gave no valid plan twice
                raise InvalidAnswer("no valid Draft after two attempts", (call, call))
            return Reply(self.plan, (call,))
        self.prompts.append(prompt)
        if schema.__name__ == "Queries":
            return Reply(schema.model_validate({"queries": ["words of a report"]}), (call,))
        if schema.__name__ == "Formula":
            nothing: dict[str, object] = {"calculation": "", "results": [], "missing": []}
            return Reply(schema.model_validate(nothing | dict(next(self.formulas, {}))), (call,))
        if schema.__name__ == "Reading":
            return Reply(schema.model_validate(next(self.readings)), (call,))
        fields = [name for name in schema.model_fields if name.startswith("figure_")]
        plain = {"quantity": "", "statements": []}
        return Reply(
            schema.model_validate(plain | dict.fromkeys(fields, "asked for") | dict(self.choice)),
            (call,),
        )


def written(
    *steps: Mapping[str, object], period: str = "2025", others: Sequence[str] = ()
) -> Draft:
    return Draft.model_validate({"period": period, "other_companies": [*others], "steps": steps})
