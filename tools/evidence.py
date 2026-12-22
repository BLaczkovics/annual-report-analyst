"""Run a command and keep its output as proof.

    python -m tools.evidence AC-06 --req GR-5 --config model=qwen3:8b -- <command>

writes docs/evidence/AC-06/output.txt and run.json, which says when, on which commit, with which
command, configuration and hardware the output was produced.
"""

import argparse
import json
import os
import platform
import re
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

from tools.repo import ROOT, commit

# A loop in a shell goes on after a crash and can still end well.
CRASH = "Traceback (most recent call last)"
SETTINGS = ("ANALYST_", "LLM_", "OLLAMA_")


def _system(name: str) -> str:
    """What Linux says about the machine. Other systems do not have these files."""
    try:
        return Path("/proc", name).read_text()
    except OSError:
        return ""


def hardware() -> dict[str, str]:
    cpu = re.search(r"model name\s*:\s*(.+)", _system("cpuinfo"))
    memory = re.search(r"MemTotal:\s*(\d+) kB", _system("meminfo"))
    found = {
        "cpu": cpu.group(1) if cpu else platform.processor(),
        "memory": f"{int(memory.group(1)) / 1024**2:.1f} GiB" if memory else "unknown",
        "gpu": "none",
    }
    if shutil.which("nvidia-smi"):
        fields = "--query-gpu=name,memory.total,driver_version"
        query = ["nvidia-smi", fields, "--format=csv,noheader"]
        result = subprocess.run(query, capture_output=True, text=True)
        if result.returncode == 0:
            found["gpu"] = result.stdout.strip()
    return found


def without_folders(text: str) -> str:
    """Shorten local paths, which say nothing about the result and name the user."""
    return text.replace(str(ROOT), ".").replace(str(Path.home()), "~")


def record(
    case: str,
    command: list[str],
    requirements: list[str],
    config: dict[str, str],
    folder: Path,
    output_name: str = "output.txt",
) -> int:
    """Run the command, store its output and run.json, and return its exit code."""
    started = datetime.now().astimezone()
    result = subprocess.run(
        command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, cwd=ROOT
    )
    exit_code = result.returncode or int(CRASH in result.stdout)
    target = folder / case
    target.mkdir(parents=True, exist_ok=True)
    (target / output_name).write_text(without_folders(result.stdout), encoding="utf-8")
    environment = {k: v for k, v in sorted(os.environ.items()) if k.startswith(SETTINGS)}
    run: dict[str, Any] = {
        "id": case,
        "requirements": sorted(requirements),
        "date": started.isoformat(timespec="seconds"),
        "seconds": round((datetime.now().astimezone() - started).total_seconds(), 1),
        "commit": commit(),
        "command": command,
        "exit_code": exit_code,
        "output": output_name,
        "configuration": environment | config,
        "hardware": hardware(),
    }
    text = json.dumps(run, indent=2, ensure_ascii=False) + "\n"
    (target / "run.json").write_text(without_folders(text), encoding="utf-8")
    return exit_code


def parse(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run a command and keep its output as proof.")
    parser.add_argument("case", help="acceptance case or task, such as AC-06 or T02")
    parser.add_argument("--req", action="append", default=[], help="requirement shown to be met")
    parser.add_argument("--config", action="append", default=[], metavar="NAME=VALUE")
    parser.add_argument("--output", default="output.txt", help="name of the output file")
    parser.usage = "%(prog)s CASE [--req ID] [--config NAME=VALUE] [--output NAME] -- COMMAND"
    split = argv.index("--") if "--" in argv else len(argv)
    args = parser.parse_args(argv[:split])
    args.command = argv[split + 1 :]
    if not args.command:
        parser.error("no command given")
    args.config = dict(item.split("=", 1) for item in args.config)
    return args


def main() -> int:
    args = parse(sys.argv[1:])
    folder = ROOT / "docs" / "evidence"
    code = record(args.case, args.command, args.req, args.config, folder, args.output)
    print(f"docs/evidence/{args.case}/run.json, exit code {code}")
    return code


if __name__ == "__main__":
    sys.exit(main())
