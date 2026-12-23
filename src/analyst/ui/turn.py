"""A question with everything that is shown about it. The page keeps these."""

import logging
from collections.abc import Iterator
from dataclasses import dataclass, field

from langgraph.graph import END, START

from analyst.compose import plain
from analyst.graph.build import Analyst
from analyst.llm import LLMError, NotRecorded
from analyst.types import Answer, SearchResult
from analyst.ui.describe import after_failure, describe, describe_search

NO_RECORDING = (
    "This question has no recorded answer. Without a model, the app can answer only the recorded"
    " questions: they are in the list below. Capital letters and the mark at the end do not matter,"
    " but every word does. To ask anything else, start it with a model: `docker compose up`."
)


@dataclass
class Turn:
    question: str
    steps: list[str] = field(default_factory=list)  # one line for each, as markdown
    path: list[str] = field(default_factory=list)  # the nodes in their order, without the search
    seconds: float = 0
    searches: list[SearchResult] = field(default_factory=list)
    answer: Answer | None = None
    error: str = ""
    warning: str = ""  # the model failed while writing, and text is missing
    note: str = ""  # the same, but the answer has what was asked for
    is_finished: bool = False  # not if the page went on to another question in between
    recorded: bool = False  # answered from recordings, in replay mode

    @property
    def label(self) -> str:
        if self.error:
            return "Stopped"
        if not self.is_finished:
            return "Stopped before the answer was ready"
        if self.recorded:
            return f"Recorded answer, replayed in {self.seconds:.1f} s"
        return f"Done in {self.seconds:.1f} s"

    def run(self, analyst: Analyst) -> Iterator[str]:
        """Answer the question. Yields the name of each step that begins."""
        failed = ""  # in any draft: the second one does not repeat everything
        self.path.append(START)
        try:
            for event in analyst.watch(self.question):
                if event.state is None or event.seconds is None:
                    if not event.inside:
                        self.path.append(event.node)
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
                    if "draft" in event.state:
                        failed = event.state["draft"].failed or failed
                    if failed and self.answer:
                        logging.warning("The model failed while writing: %s", failed)
                        said, is_missing = after_failure(event.state)  # type: ignore[arg-type]
                        self.warning, self.note = (said, "") if is_missing else ("", said)
                indent = "- " if event.inside else ""
                self.steps.append(
                    f"{indent}**{event.node}** ({event.seconds:.1f} s): {plain(text)}"
                )
        except NotRecorded as error:
            logging.info("Not recorded: %s", error)
            self.error, self.answer = NO_RECORDING, None
        except LLMError as error:
            logging.warning("The model failed: %s", error)
            self.error, self.answer = str(error), None
        except Exception as error:  # the question and its steps stay on the page
            logging.exception("The question could not be answered")
            self.error, self.answer = plain(f"{type(error).__name__}: {error}"), None
        if self.answer:
            self.path.append(END)
        self.is_finished = True
