"""Start the app from a fresh clone, as someone new would, and ask it one question (AC-10).

    python -m tools.fresh replay BRANCH

Clones the branch into a new folder, builds without Docker's cache, starts it with the command that
the user guide gives, waits until the page is up, and clicks the first example on the page. Prints
each command and what came of it. At the end the containers and the folder are removed. The image
stays, under the same name as the one the guide builds.
"""

import os
import subprocess
import sys
import tempfile
import time
from collections.abc import Sequence
from pathlib import Path

from tools.repo import ROOT

# What the user guide says for each way to start it: the command, and the service it starts.
MODES = {"replay": (["docker", "compose", "up", "--detach", "replay"], "replay")}
PROJECT = "fresh"  # other container names than those of a copy that is already running
ASK = """
from streamlit.testing.v1 import AppTest
page = AppTest.from_file("src/analyst/ui/app.py").run(timeout=60)
question = page.button[0].label
page = page.button[0].click().run(timeout=120)
print("Question:", question)
print("Status:", page.status[0].label)
print("Notice:", page.info[0].value)
print("Answer:", page.chat_message[1].markdown[0].value)
"""


def shown(command: Sequence[str], folder: str) -> str:
    """Run a command in the clone, print it and what it gives, and return the output."""
    print("$", " ".join(command), flush=True)
    env = os.environ | {"COMPOSE_PROJECT_NAME": PROJECT}
    result = subprocess.run(command, cwd=folder, env=env, capture_output=True, text=True)
    output = (result.stdout + result.stderr).strip()
    print(output[-3000:], flush=True)
    if result.returncode:
        raise SystemExit(f"failed with exit code {result.returncode}")
    return output


def healthy(service: str, folder: str, seconds: int = 300) -> None:
    for _ in range(seconds):
        found = subprocess.run(
            ["docker", "compose", "ps", "--format", "{{.Health}}", service],
            cwd=folder,
            env=os.environ | {"COMPOSE_PROJECT_NAME": PROJECT},
            capture_output=True,
            text=True,
        ).stdout.strip()
        if found == "healthy":
            print(f"{service}: healthy", flush=True)
            return
        time.sleep(1)
    raise SystemExit(f"{service} was not healthy after {seconds} s")


def main(arguments: Sequence[str]) -> int:
    if len(arguments) != 2 or arguments[0] not in MODES:
        print(__doc__)
        return 2
    mode, branch = arguments
    start, service = MODES[mode]
    origin = subprocess.run(
        ["git", "remote", "get-url", "origin"], cwd=ROOT, capture_output=True, text=True, check=True
    ).stdout.strip()
    with tempfile.TemporaryDirectory() as parent:
        folder = str(Path(parent) / "annual-report-analyst")
        began = time.perf_counter()
        shown(["git", "clone", "--quiet", "--depth", "1", "--branch", branch, origin, folder], ".")
        try:
            shown(["docker", "compose", "build", "--no-cache", "--quiet", service], folder)
            shown(start, folder)
            healthy(service, folder)
            shown(["docker", "compose", "exec", "-T", service, "python", "-c", ASK], folder)
            print(f"From the clone to the answer: {time.perf_counter() - began:.0f} s")
        finally:
            shown(["docker", "compose", "down"], folder)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
