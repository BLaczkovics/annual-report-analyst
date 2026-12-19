"""Print how the app answers questions, node by node.

python -m tools.trace "What was OMV's revenue in 2024?" "MOL"
"""

import sys

from analyst.config import Settings
from analyst.graph.build import Analyst
from analyst.llm import LLM
from analyst.store import Store
from analyst.ui.describe import describe


def main() -> int:
    settings = Settings.from_env()
    analyst = Analyst(LLM(settings), Store(settings.database))
    for question in sys.argv[1:]:
        print(f"Question: {question}")
        for node, state in analyst.stream(question):
            print(f"  {node:<10} {describe(node, state)}")
        answer = state["answer"]
        print(f"  {'refused' if answer.refused else 'answer'}: {answer.text}")
        print(f"  figures in the answer: {len(answer.figures)}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
