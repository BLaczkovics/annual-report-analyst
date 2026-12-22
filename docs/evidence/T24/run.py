"""Runs the commands of the user guide as they are written there, and says what came out.

    PYTHONPATH=. uv run python docs/evidence/T24/run.py

Needs an NVIDIA GPU, downloaded models and reports, and nothing else on the ports 8501 and 11434.
Everything a command prints is in .build/guide/. Takes about 20 minutes and starts the app again
at the end. What the commands change in the recordings and the data is counted and put back.
"""

import os
import shutil
import signal
import subprocess
import sys
import time
import urllib.request
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path

from tools.guide import GUIDE, commands
from tools.repo import ROOT

LOGS = ROOT / ".build/guide"
CHANGED = ("tests/recordings", "data/analyst.duckdb", "data/pages")
EXAMPLE = ROOT / "docs/evidence/AC-00"
IN_DOCKER = "docker compose run --rm evaluate"
FINAL = "uv run python -m tools.verification --final"

# They write the database, which the others read.
FIRST = ["docker compose run --rm ingest", "docker compose run --rm ingest --all"]
# Three rows at the same time: one keeps the processor busy, one the GPU, one is light.
ROWS = [
    [
        "make page",
        "make check",
        FINAL,
        f"{IN_DOCKER} ingest.parse",
        f"{IN_DOCKER} evaluation.add_report",
    ],
    [
        f"{IN_DOCKER} evaluation.search",
        f'{IN_DOCKER} analyst.rag "Does MOL hold any cryptocurrencies?" MOL 2025',
        f'{IN_DOCKER} tools.trace "What was OMV\'s revenue in 2024?" "cash MOL"',
        f"{IN_DOCKER} evaluation.plans evaluation",
        "docker compose stop app",
        f"{IN_DOCKER} evaluation.passages models qwen3:8b",
        f"{IN_DOCKER} evaluation.passages rerankers models/ms-marco-minilm-l6",
        "docker compose exec ollama ollama pull qwen3:1.7b",
        f"{IN_DOCKER} evaluation.models qwen3:8b",
        f'{IN_DOCKER} evaluation.baseline "What were MOL\'s total assets in 2025?"',
        f"{IN_DOCKER} evaluation.sums second",
    ],
    [
        "uv run python -m evaluation.questions",
        "uv run python -m evaluation.sentences third",
        "uv run python -m evaluation.calculations",
        "uv run python -m evaluation.score",
        "uv run python -m evaluation.timing --lines",
        "uv run python -m evaluation.load report load",
        "uv run python -m evaluation.load compare load load-two-slots",
        "LLM_MODE=replay uv run python -m evaluation.plans evaluation",
        f"{IN_DOCKER} evaluation.extraction",
        f"{IN_DOCKER} evaluation.xbrl",
        f"{IN_DOCKER} ingest.chunk",
        "uv run python -m ingest.manifest data/raw",
        "uv run python -m tools.image",
        "uv run python -m tools.guide",
        "make reranker",
    ],
]
STARTS = [
    "docker compose stop",
    "docker compose down",
    "cp docker/gpu.env .env",
    "docker compose up",
    "docker compose up --build",
    "LLM_SEED=8 docker compose up",
    "docker compose up replay",
    "docker compose --profile replay down",
]
# With an Ollama on this machine, here a container that publishes its port.
WITH_OLLAMA = [
    "OLLAMA_BASE_URL=http://host.docker.internal:11434 docker compose up --no-deps app",
    'LLM_MODE=record uv run python -m tools.trace "What were MOL\'s total assets in 2025?"',
    "LLM_MODE=record uv run pytest -k real_model",
]
LAST = ["uv run python -m tools.evidence AC-00 --req EV-1 -- uv run python -m evaluation.questions"]

LOAD = f"{IN_DOCKER} evaluation.load run load"
REPLACES = (
    "replaces stored results that points by hand or the documents belong to; its own proof is"
)
NOT_RUN = {
    f"{IN_DOCKER} evaluation.answers": f"{REPLACES} AC-11",
    f"{LOAD} 1 200": f"{REPLACES} AC-12",
    f"{LOAD} 2 50": f"{REPLACES} AC-12",
    f"{LOAD} 4 50": f"{REPLACES} AC-12",
    "docker compose exec ollama timeout 3600 nvidia-smi"
    " --query-gpu=timestamp,utilization.gpu,memory.used --format=csv,noheader,nounits -l 1"
    " > evaluation/results/load/gpu.csv": f"{REPLACES} AC-12",
    "uv run python -m tools.fresh replay main": "needs a clone of main; its own proof is AC-10",
    "uv run python -m tools.fresh cpu main": "needs a clone of main; its own proof is AC-10",
    "uv run python -m tools.fresh gpu main": "needs a clone of main; its own proof is AC-10",
}

EXPECTED = {FINAL: 1}  # before the release, something is always open
ORDER = [*FIRST, *(command for row in ROWS for command in row), *STARTS, *WITH_OLLAMA, *LAST]


def run(command: str) -> tuple[str, int, float]:
    log = LOGS / f"{ORDER.index(command) + 1:02}.txt"
    began = time.monotonic()
    with log.open("w", encoding="utf-8") as output:
        process = subprocess.Popen(
            ["bash", "-c", command],
            cwd=ROOT,
            stdin=subprocess.DEVNULL,
            stdout=output,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
        try:
            if " compose up" in command:
                replay = command.endswith(" replay")
                code = use_page(process, output.fileno(), *(("replay", 8502) if replay else ()))
            else:
                code = process.wait(1500)
        finally:  # as with Ctrl+C. What it changes can only be put back once it has ended
            if process.poll() is None:
                os.killpg(process.pid, signal.SIGINT)
                process.wait(120)
    seconds = time.monotonic() - began
    with (LOGS / "progress.txt").open("a", encoding="utf-8") as progress:
        progress.write(f"{time.strftime('%H:%M:%S')} exit {code}, {seconds:.0f} s: {command}\n")
    return command, code, seconds


def use_page(
    process: subprocess.Popen[bytes], output: int, service: str = "app", port: int = 8501
) -> int:
    """Wait for the page and ask a question on it."""
    for _ in range(300):
        if process.poll() is not None:
            return process.returncode or 1  # it should have kept running
        try:
            urllib.request.urlopen(f"http://localhost:{port}/_stcore/health", timeout=2).close()
            break
        except OSError:
            time.sleep(1)
    else:
        return 1
    with (ROOT / "docs/evidence/T24/ask.py").open("rb") as question:
        ask = ["docker", "compose", "exec", "-T", service, "python", "-"]
        return subprocess.run(
            ask, cwd=ROOT, stdin=question, stdout=output, stderr=output, timeout=300
        ).returncode


@contextmanager
def ollama() -> Iterator[None]:
    quiet = {"cwd": ROOT, "check": True, "capture_output": True, "text": True}
    images = subprocess.run(["docker", "compose", "config", "--images"], **quiet).stdout.split()  # type: ignore[call-overload]
    image = next(name for name in images if name.startswith("ollama/"))
    start = "docker run -d --rm --name host-ollama --gpus all -p 127.0.0.1:11434:11434"
    subprocess.run(
        [*start.split(), "-v", "annual-report-analyst_models:/root/.ollama", image], **quiet
    )  # type: ignore[call-overload]
    try:
        yield
    finally:
        subprocess.run(["docker", "stop", "host-ollama"], **quiet)  # type: ignore[call-overload]


def files() -> dict[Path, bytes]:
    found = (path for name in CHANGED for path in (ROOT / name, *(ROOT / name).glob("*")))
    return {path: path.read_bytes() for path in found if path.is_file()}


def put_back(before: dict[Path, bytes]) -> str:
    after = files()
    for path in after.keys() - before.keys():
        path.unlink()
    changed = [path for path, content in before.items() if after.get(path) != content]
    for path in changed:
        path.write_bytes(before[path])
    names = ", ".join(sorted(str(path.relative_to(ROOT)) for path in changed)) or "none"
    return f"{len(before)} files. New: {len(after.keys() - before.keys())}. Different: {names}."


def main() -> int:
    text = (ROOT / GUIDE).read_text(encoding="utf-8")
    if differing := set(commands(text)) ^ {*ORDER, *NOT_RUN}:
        sys.exit("Only in the guide or only in this script:\n" + "\n".join(sorted(differing)))
    if EXAMPLE.exists():
        sys.exit(f"{EXAMPLE} is there already, and the last command would write into it")
    settings = ROOT / ".env"
    if settings.exists() and settings.read_bytes() != (ROOT / "docker/gpu.env").read_bytes():
        sys.exit("There is a .env of your own, and one of the commands would replace it")
    shutil.rmtree(LOGS, ignore_errors=True)
    LOGS.mkdir(parents=True)

    before = files()
    try:
        results = [run(command) for command in FIRST]
    finally:
        read_again = put_back(before)
    with ThreadPoolExecutor() as pool:
        for row in pool.map(lambda row: [run(command) for command in row], ROWS):
            results += row
    results += [run(command) for command in STARTS]
    try:
        with ollama():
            results += [run(command) for command in WITH_OLLAMA]
    finally:
        recorded = put_back(before)
    results += [run(command) for command in LAST]
    shutil.rmtree(EXAMPLE, ignore_errors=True)
    subprocess.run(["docker", "compose", "up", "-d"], cwd=ROOT, capture_output=True)

    wrong = [command for command, code, _ in results if code != EXPECTED.get(command, 0)]
    print(f"{len(results)} commands, as written in the user guide. Not as expected: {len(wrong)}\n")
    print("| Command | Exit code | Seconds | Last line |\n|---|---|---|---|")
    for command, code, seconds in results:
        log = (LOGS / f"{ORDER.index(command) + 1:02}.txt").read_text("utf-8", errors="replace")
        last = next((line.strip() for line in reversed(log.splitlines()) if line.strip()), "")
        shown = last.replace("|", "\\|")[:140]
        print(f"| `{command}` | {code} | {seconds:.0f} | {shown} |")
    print("\n| Command that was not run here | Why |\n|---|---|")
    for command, reason in NOT_RUN.items():
        print(f"| `{command}` | {reason} |")
    print(f"\nData and recordings after reading all reports again: {read_again}")
    print(f"\nAfter recording again: {recorded}")
    return bool(wrong)


if __name__ == "__main__":
    sys.exit(main())
