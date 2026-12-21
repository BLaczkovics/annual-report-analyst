"""Start the app from a fresh clone, as someone new would, and ask it one question (AC-10).

    python -m tools.fresh replay BRANCH

Clones a branch of this repository, as it is committed and pushed, into a new folder. Builds it
with an empty builder of its own, so that every package is downloaded, starts it with the command
that the user guide gives, waits until the page is up, and clicks the first example on the page.
Prints each command and what came of it. At the end the containers, the builder and the folder are
removed. The image stays, under the name the guide builds.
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
BUILDER = "fresh-start"  # its own, empty: --no-cache would keep the cache of downloaded packages
ASK = """
from streamlit.testing.v1 import AppTest
page = AppTest.from_file("src/analyst/ui/app.py").run(timeout=60)
question = page.button[0].label
page = page.button[0].click().run(timeout=120)
print("Question:", question)
print("Status:", page.status[0].label)
print("Notice:", page.info[0].value)
steps = len(page.status[0].markdown)  # the steps stand first, in their box
print("Answer:", page.chat_message[1].markdown[steps].value)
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


def build(service: str) -> list[str]:
    return ["docker", "compose", "build", "--builder", BUILDER, service]


def stop(service: str) -> list[str]:
    """docker compose down alone leaves a service of a profile running."""
    return ["docker", "compose", "--profile", service, "down"]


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
    with tempfile.TemporaryDirectory() as parent:
        folder = str(Path(parent) / "annual-report-analyst")
        began = time.perf_counter()
        source = ROOT.as_uri()
        shown(["git", "clone", "--quiet", "--depth", "1", "--branch", branch, source, folder], ".")
        try:
            shown(
                ["docker", "buildx", "create", "--name", BUILDER, "--driver", "docker-container"],
                folder,
            )
            shown(build(service), folder)
            shown(start, folder)
            healthy(service, folder)
            shown(["docker", "compose", "exec", "-T", service, "python", "-c", ASK], folder)
            print(f"From the clone to the answer: {time.perf_counter() - began:.0f} s")
        finally:
            shown(stop(service), folder)
            shown(["docker", "buildx", "rm", "--force", BUILDER], folder)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
