"""Start the app from a fresh clone, as someone new would, and ask it one question (AC-10).

    python -m tools.fresh replay|cpu|gpu BRANCH

Clones a pushed branch from GitHub into a new folder, and starts it with the commands of the README,
without the variables this machine has for the app, Ollama or Compose. It is built with an empty
builder of its own, so that every package is downloaded, and it gets an empty volume, so that the
models are downloaded too (6.4 GB, not in replay mode). Then it opens the address that the README
gives, waits until the models are there, and clicks the first example, with Streamlit's own test
browser inside the container. Prints each command and what came of it. At the end everything is
removed, and an app image that was there before has its name back.

What it cannot show: Git uses the login of this machine. Images that are there already are not
downloaded again; the first lines say which. The ports 8501 and 8502 have to be free.
"""

import os
import subprocess
import sys
import tempfile
import time
from collections.abc import Sequence
from pathlib import Path
from urllib.request import urlopen

from tools.guide import REPOSITORY

SOURCE = f"{REPOSITORY}.git"
IMAGE = "annual-report-analyst-app"
PAGES = {"replay": "http://localhost:8502", "app": "http://localhost:8501"}
# What the README says for each way to start: the commands, and the service that has the page.
MODES = {
    "replay": ([["docker", "compose", "up", "--detach", "replay"]], "replay"),
    "cpu": ([["docker", "compose", "up", "--detach"]], "app"),
    "gpu": ([["cp", "docker/gpu.env", ".env"], ["docker", "compose", "up", "--detach"]], "app"),
}
PROJECT = "fresh"  # other containers and another volume than those of a copy that is already here
BUILDER = "fresh-start"  # its own, empty: --no-cache would keep the cache of downloaded packages
OURS = (
    "ANALYST_",
    "APP_",
    "BUILDX_",
    "COMPOSE_",
    "EMBEDDING_",
    "LLM_",
    "OLLAMA_",
    "REPLAY_",
    "RERANKER_",
)
ASK = """
import time
from streamlit.testing.v1 import AppTest
began = time.monotonic()
page = AppTest.from_file("src/analyst/ui/app.py").run(timeout=900)
while page.button[0].disabled:
    waited = time.monotonic() - began
    if waited > 7200:
        raise SystemExit("no models after two hours")
    print(f"{waited / 60:.0f} min:", page.info[0].value, flush=True)
    time.sleep(30)
    page.run(timeout=900)
print(f"The page can be used after {time.monotonic() - began:.0f} s", flush=True)
for box in (*page.info, *page.success, *page.warning, *page.error):
    print("Notice:", box.value, flush=True)
question = page.button[0].label
page = page.button[0].click().run(timeout=900)
print("Question:", question)
print("Status:", page.status[0].label)
steps = len(page.status[0].markdown)  # the steps stand first, in their box
answer = page.chat_message[1].markdown[steps].value
print("Answer:", answer)
if "HUF 8,193,438 million" not in answer:
    raise SystemExit("not the expected answer")
"""


def settings() -> dict[str, str]:
    """The environment of someone new: without settings for the app, Ollama or Compose."""
    mine = {name: value for name, value in os.environ.items() if not name.startswith(OURS)}
    return mine | {"COMPOSE_PROJECT_NAME": PROJECT}


def shown(command: Sequence[str], folder: str) -> str:
    """Run a command in the clone and print it, with the end of what it gives."""
    print("$", " ".join(command), flush=True)
    result = subprocess.run(command, cwd=folder, env=settings(), capture_output=True, text=True)
    print((result.stdout + result.stderr).strip()[-3000:], flush=True)
    if result.returncode:
        raise SystemExit(f"failed with exit code {result.returncode}")
    return result.stdout.strip()


def leftovers() -> list[str]:
    """What another run has here: it may still be going on, or its models may be complete."""
    found = shown(["docker", "ps", "--all", "--format", "{{.Names}}"], ".").splitlines()
    found += shown(["docker", "volume", "ls", "--quiet"], ".").splitlines()
    return [n for n in found if BUILDER in n or n.startswith((f"{PROJECT}-", f"{PROJECT}_"))]


def image() -> str:
    """The id of the app image, or nothing. Every copy of the repository uses the same name."""
    return shown(["docker", "images", "--quiet", "--no-trunc", IMAGE], ".")


def ask(service: str, folder: str) -> None:
    """Use the page from inside its container. Its lines appear at once: a download takes long."""
    command = ["docker", "compose", "exec", "-T", service, "python", "-c"]
    print("$", " ".join(command), "(clicks the first example)", flush=True)
    with subprocess.Popen([*command, ASK], cwd=folder, env=settings(), text=True,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT) as process:  # fmt: skip
        for line in process.stdout or ():
            if "ScriptRunContext" not in line:  # said by Streamlit without a browser
                print(line, end="", flush=True)
    if process.returncode:
        raise SystemExit(f"failed with exit code {process.returncode}")


def build(service: str) -> list[str]:
    return ["docker", "compose", "build", "--builder", BUILDER, service]


def stop() -> list[str]:
    """docker compose down alone leaves a service of a profile running."""
    return ["docker", "compose", "--profile", "replay", "down", "--volumes"]


def healthy(service: str, folder: str, seconds: int = 300) -> None:
    for _ in range(seconds):
        found = subprocess.run(
            ["docker", "compose", "ps", "--format", "{{.Health}}", service],
            cwd=folder,
            env=settings(),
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
    commands, service = MODES[mode]
    with tempfile.TemporaryDirectory() as parent:
        folder = str(Path(parent) / "annual-report-analyst")
        shown(["docker", "images", "--format", "{{.Repository}} {{.Size}}"], ".")
        if found := leftovers():
            raise SystemExit(f"left by another run, or in use by it: {', '.join(found)}")
        before = image()
        began = time.perf_counter()

        def passed(what: str) -> None:
            print(f"--- {what}: {time.perf_counter() - began:.0f} s after the start", flush=True)

        shown(["git", "clone", "--quiet", "--depth", "1", "--branch", branch, SOURCE, folder], ".")
        try:
            shown(
                ["docker", "buildx", "create", "--name", BUILDER, "--driver", "docker-container"],
                folder,
            )
            shown(build(service), folder)
            passed("app built")
            for command in commands:
                shown(command, folder)
            healthy(service, folder)
            with urlopen(PAGES[service], timeout=30) as page:
                print(f"{PAGES[service]}: {page.status}", flush=True)
            passed("page opens")
            ask(service, folder)
            passed("first answer")
        except BaseException:  # the reason would go with the containers
            subprocess.run(
                ["docker", "compose", "logs", "--tail", "60"], cwd=folder, env=settings()
            )
            raise
        finally:
            shown(stop(), folder)
            shown(["docker", "buildx", "rm", "--force", BUILDER], folder)
            built = image()
            if before and built != before:
                shown(["docker", "image", "tag", before, IMAGE], ".")
                shown(["docker", "image", "rm", built], ".")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
