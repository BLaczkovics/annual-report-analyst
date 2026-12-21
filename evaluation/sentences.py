"""Count which wrong sentences the verifier catches, and which right ones it stops.

    python -m evaluation.sentences open
    python -m evaluation.sentences held_out
    python -m evaluation.sentences second
    python -m evaluation.sentences third

A file has right sentences about real passages, and wrong ones: errors of the language model or
planted ones. Each was judged against its passage. The checks were written with the open file. Each
of the others was unseen until its first run, which is kept in docs/evidence/T22*. After that run
the checks were improved with it, so a later run says less.
"""

import json
import sys
from collections.abc import Iterator, Sequence
from pathlib import Path
from typing import Literal, NamedTuple

from pydantic import BaseModel

from analyst.quotes import whole_sentence
from analyst.store import Store
from analyst.types import Finding, Passage
from analyst.verify import problem

FOLDER = Path(__file__).parent
DATABASE = FOLDER.parent / "data" / "analyst.duckdb"


class Judged(BaseModel):
    passage: str  # its id
    by: Literal["model", "planted"]
    quote: str
    sentence: str
    right: bool
    error: str  # the kind of it, empty if the sentence is right


class Checked(NamedTuple):
    judged: Judged
    reason: str | None  # why the verifier stops it


def passages(store: Store) -> dict[str, Passage]:
    any_order = [1.0, *(0.0 for _ in range(1023))]
    return {
        passage.id: passage
        for company, years in store.reports.items()
        for passage in store.search(company, years, any_order)
    }


def check(name: str, store: Store) -> list[Checked]:
    known = passages(store)
    text = (FOLDER / f"sentences_{name}.json").read_text(encoding="utf-8")
    checked = []
    for one in map(Judged.model_validate, json.loads(text)):
        passage = known[one.passage]
        quote = whole_sentence(passage.text, one.quote)  # as the answer step does it
        finding = Finding(passage=passage, quote=quote, sentence=one.sentence)
        checked.append(Checked(one, problem(finding)))
    return checked


def table(checked: Sequence[Checked]) -> Iterator[str]:
    yield "| Sentences | Number | Stopped |"
    yield "|---|---|---|"
    for by, name in (("model", "written by the model"), ("planted", "written for the test")):
        for right in (True, False):
            own = [c for c in checked if c.judged.by == by and c.judged.right == right]
            stopped = sum(c.reason is not None for c in own)
            yield f"| {'right' if right else 'wrong'}, {name} | {len(own)} | {stopped} |"
    yield ""
    yield "| Kind of error | By the model | Caught | Planted | Caught |"
    yield "|---|---|---|---|---|"
    wrong = [c for c in checked if not c.judged.right]
    for error in sorted({c.judged.error for c in wrong}):
        cells = []
        for by in ("model", "planted"):
            own = [c for c in wrong if c.judged.error == error and c.judged.by == by]
            cells += [len(own), sum(c.reason is not None for c in own)]
        yield f"| {error} | {' | '.join(map(str, cells))} |"


if __name__ == "__main__":
    print("\n".join(table(check(sys.argv[1], Store(DATABASE)))))
