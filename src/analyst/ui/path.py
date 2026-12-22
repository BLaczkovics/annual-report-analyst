"""The way a question took through the agent, as a picture and in words.

Nodes and ways come from the graph that runs, so the picture cannot show another one.
"""

from collections import Counter
from collections.abc import Iterable, Sequence
from itertools import groupby, pairwise

from langgraph.graph import END, START

NAMES = {START: "question", END: "answer"}  # all others are called as in the code
TAKEN = 'color="#2f7ed8" fontcolor="#2f7ed8" penwidth=2.5'
OTHER = 'color="#8c8c8c" fontcolor="#8c8c8c" penwidth=0.8'  # both for a light and a dark page
LOOK = """bgcolor=transparent; nodesep=0.4; ranksep=0.3
node [shape=box style=rounded height=0.38 fontname="sans-serif" fontsize=16]
edge [fontname="sans-serif" fontsize=15 arrowsize=0.7]"""


def dot(ways: Iterable[tuple[str, str]], steps: Sequence[str]) -> str:
    """The graph with the ways taken in bold, and how often. The others are thin and grey."""
    possible = list(ways)
    taken = Counter(pairwise(steps))
    lines = ["digraph {", LOOK]
    # What was taken comes first, here and below, so Graphviz draws it downwards.
    for node in dict.fromkeys([*steps, *(node for way in possible for node in way)]):
        look = TAKEN if node in steps else OTHER
        lines.append(f'"{node}" [label="{NAMES.get(node, node)}" {look}]')
    for way in sorted(possible, key=lambda way: [*taken, way].index(way)):
        start, end = way
        if way in taken:
            often = f' label=" {taken[way]} times"' if taken[way] > 1 else ""
            lines.append(f'"{start}" -> "{end}" [{TAKEN} weight=3{often}]')
        elif start != end and (end, start) in possible and (end, start) not in taken:
            if start < end:  # one line with two points is easier to read
                lines.append(f'"{start}" -> "{end}" [{OTHER} dir=both]')
        else:
            lines.append(f'"{start}" -> "{end}" [{OTHER}]')
    return "\n".join([*lines, "}"])


def in_words(steps: Sequence[str]) -> str:
    """For example "question → plan → facts (5 times) → synthesise → verify → answer"."""
    parts = []
    for node, same in groupby(steps):
        times = len([*same])
        parts.append(NAMES.get(node, node) + (f" ({times} times)" if times > 1 else ""))
    return " → ".join(parts) + ("" if steps[-1] == END else ", stopped there")
