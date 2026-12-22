"""Shows that the released code gives the answers of the evaluation.

    uv run python docs/evidence/T32-answers/compare.py 8bb8346

The points by hand belong to answers of an earlier commit. This asks the 20 questions with that code
and with the code that is here, both with recorded answers of the model, and compares every word.
"""

import json
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from tools.repo import ROOT

ASK = """
import json, sys, yaml
from pathlib import Path
from analyst.config import Settings
from analyst.graph.build import Analyst
from analyst.llm import LLM
from analyst.store import Store
llm = LLM(Settings.from_env({"LLM_MODE": "replay"}))
analyst = Analyst(llm, Store(Path("data/analyst.duckdb")))
for one in yaml.safe_load(Path("evaluation/questions.yaml").read_text("utf-8"))["questions"]:
    print(json.dumps([one["number"], analyst.answer(one["question"])["answer"].text]))
"""


def answers(folder: Path) -> dict[int, str]:
    paths = os.environ | {"PYTHONPATH": f"{folder / 'src'}:{folder}"}
    done = subprocess.run(
        [sys.executable, "-c", ASK], cwd=folder, env=paths, capture_output=True, text=True
    )
    if done.returncode:
        sys.exit(done.stderr)
    return dict(json.loads(line) for line in done.stdout.splitlines())


def main() -> int:
    scored = sys.argv[1]
    with tempfile.TemporaryDirectory() as name, ThreadPoolExecutor() as pool:
        copy = Path(name, "copy")
        for command in (
            ["clone", "--quiet", "--shared", "--no-checkout", str(ROOT), str(copy)],
            ["-C", str(copy), "checkout", "--quiet", scored],
        ):
            subprocess.run(["git", *command], check=True)
        before, now = pool.map(answers, (copy, ROOT))
    other = [number for number in before if before[number] != now.get(number)]
    print(f"{len(now)} questions, code of {scored} and of this commit.")
    print(f"Answers with other words: {len(other)} {other or ''}".rstrip())
    return int(bool(other) or len(now) != 20 or before.keys() != now.keys())


if __name__ == "__main__":
    sys.exit(main())
