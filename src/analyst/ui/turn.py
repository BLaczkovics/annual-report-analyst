"""A question with everything that is shown about it. The page keeps these."""

from collections.abc import Iterator
from dataclasses import dataclass, field

from analyst.graph.build import Analyst
from analyst.llm import LLMError
from analyst.types import Answer, SearchResult
from analyst.ui.describe import describe, describe_search


@dataclass
class Turn:
    question: str
    steps: list[str] = field(default_factory=list)  # one line for each, as markdown
    seconds: float = 0
    searches: list[SearchResult] = field(default_factory=list)
    answer: Answer | None = None
    error: str = ""

    @property
    def label(self) -> str:
        return "Stopped" if self.error else f"Done in {self.seconds:.1f} s"

    def run(self, analyst: Analyst) -> Iterator[str]:
        """Answer the question. Yields the name of each step that begins."""
        try:
            for event in analyst.watch(self.question):
                if event.state is None or event.seconds is None:
                    yield event.node
                    continue
                if event.inside:
                    text = describe_search(event.node, event.state)  # type: ignore[arg-type]
                else:
                    text = describe(event.node, event.state)  # type: ignore[arg-type]
                    self.seconds += event.seconds
                    results = event.state.get("results", {}).values()
                    self.searches = [result.search for result in results if result.search]
                    self.answer = event.state.get("answer")
                indent = "- " if event.inside else ""
                self.steps.append(f"{indent}**{event.node}** ({event.seconds:.1f} s): {text}")
        except LLMError as error:
            self.error, self.answer = str(error), None
