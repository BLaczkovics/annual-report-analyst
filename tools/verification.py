"""Join requirements, tests, stored proof and manual checks on one page.

    python -m tools.verification            write docs/verification.md
    python -m tools.verification --check    fail if there is a gap or the page is out of date
    python -m tools.verification --final    as --check, nothing may be open, and no proof may be
                                            older than the code, except those in kept.yaml

A requirement is open until every task that covers it is marked done in tasks.md. From then on it
needs a passing test, stored proof of a successful run, or a manual check that was carried out.
"""

import argparse
import json
import re
import subprocess
import sys
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from tools.repo import ROOT, commit

PAGE = Path("docs/verification.md")
KEPT = Path("docs/evidence/kept.yaml")  # proof that cannot be repeated, with the reason
# What an app or a result is made of. A change of anything else leaves the proof as it was.
CODE = ("src", "ingest", "evaluation", "data", "docker", "*Dockerfile*", "*.yml", "uv.lock")
# How an answer is shown. A change here concerns only proof made in a browser or by a fresh start.
SHOWN = ("src/analyst/ui", "src/analyst/workbook.py")
ON_THE_PAGE = ("playwright", "tools.fresh")
VERSION = '^version = "[0-9.]*"$'  # another package in uv.lock also changes its checksums
ID = re.compile(r"\b[A-Z]{2,3}-\d+\b")


@dataclass
class Requirement:
    id: str
    section: str
    text: str
    tasks: dict[str, bool] = field(default_factory=dict)  # task -> done
    tests: dict[str, set[str]] = field(default_factory=dict)  # test -> outcomes
    proof: list[dict[str, Any]] = field(default_factory=list)
    manual: dict[str, Any] | None = None

    @property
    def failed(self) -> bool:
        return any("failed" in outcomes for outcomes in self.tests.values()) or any(
            run["exit_code"] != 0 for run in self.proof
        )

    @property
    def shown(self) -> bool:
        """At least one test ran and passed, one run succeeded, or one manual check was done."""
        return (
            any("passed" in outcomes for outcomes in self.tests.values())
            or any(run["exit_code"] == 0 for run in self.proof)
            or bool(self.manual and self.manual.get("done"))
        )

    @property
    def finished(self) -> bool:
        return bool(self.tasks) and all(self.tasks.values())

    @property
    def result(self) -> str:
        if self.failed:
            return "**failed**"
        if self.finished:
            return "passed" if self.shown else "**no proof**"
        return "in progress" if self.shown else "open"


def read_requirements(text: str) -> dict[str, Requirement]:
    found: dict[str, Requirement] = {}
    section = ""
    for line in text.splitlines():
        if line.startswith("## "):
            section = re.sub(r"^## (\d+\. )?", "", line)
        elif match := re.match(r"- \*\*([A-Z]{2,3}-\d+)\*\*\s+(.+)", line):
            sentence = re.split(r"(?<=[a-z0-9)`])[.:] ", match.group(2))[0].rstrip(".:")
            found[match.group(1)] = Requirement(match.group(1), section, sentence)
    return found


def read_tasks(text: str) -> dict[str, tuple[bool, list[str]]]:
    """Return for each task whether it is done and which requirements it covers."""
    found = {}
    for block in re.split(r"^### ", text, flags=re.MULTILINE)[1:]:
        covers = re.search(r"^- \*\*Covers:\*\*(.*?)(·|$)", block, flags=re.MULTILINE)
        task = block.split()[0]
        done = re.search(r"^- \*\*Status:\*\* done\b", block, flags=re.MULTILINE) is not None
        if not done and re.search(r"^\W*Status\b", block, flags=re.MULTILINE):
            raise ValueError(f"{task}: write the status as '- **Status:** done', or leave it out")
        found[task] = (done, ID.findall(covers.group(1)) if covers else [])
    return found


def collect(root: Path) -> tuple[list[Requirement], list[str]]:
    """Read everything that says something about a requirement, and list what is wrong."""
    requirements = read_requirements((root / "requirements.md").read_text(encoding="utf-8"))
    problems: list[str] = []

    def known(id_: str, where: str) -> Requirement | None:
        if id_ not in requirements:
            problems.append(f"{where} names {id_}, which is not in requirements.md")
        return requirements.get(id_)

    for task, (done, covers) in read_tasks((root / "tasks.md").read_text(encoding="utf-8")).items():
        for id_ in covers:
            if requirement := known(id_, task):
                requirement.tasks[task] = done

    path = root / ".build" / "tests.json"
    results: dict[str, Any] = {"complete": False, "tests": []}
    if path.exists():
        results = json.loads(path.read_text(encoding="utf-8"))
    if not path.exists():
        problems.append("the tests have not been run here; run `make test`")
    elif not results["complete"]:
        problems.append("the last test run was only a part of the tests; run `make test`")
    for test in results["tests"]:
        name = re.sub(r"\[.*$", "", test["name"])
        for id_ in test["requirements"]:
            if requirement := known(id_, name):
                requirement.tests.setdefault(name, set()).add(test["outcome"])

    for path in sorted((root / "docs" / "evidence").glob("*/run.json")):
        run = json.loads(path.read_text(encoding="utf-8"))
        for id_ in run["requirements"]:
            if requirement := known(id_, run["id"]):
                requirement.proof.append(run)

    manual = root / "docs" / "manual-checks.yaml"
    if manual.is_file():
        checks = yaml.safe_load(manual.read_text(encoding="utf-8")) or {}
        for id_, check in checks.items():
            if requirement := known(id_, "manual-checks.yaml"):
                requirement.manual = check

    return list(requirements.values()), problems


def gaps(requirements: list[Requirement], final: bool = False) -> list[str]:
    found = []
    for r in requirements:
        if not r.tasks:
            found.append(f"{r.id}: no task covers it")
        if r.failed:
            found.append(f"{r.id}: a test or a stored run failed")
        elif r.finished and not r.shown:
            found.append(f"{r.id}: {', '.join(r.tasks)} done, but no test, proof or manual check")
        elif final and not r.finished:
            found.append(f"{r.id}: still open")
    return found


def read_kept(root: Path) -> dict[str, str]:
    path = root / KEPT
    found = yaml.safe_load(path.read_text(encoding="utf-8")) if path.is_file() else None
    return {id_: reason or "" for id_, reason in (found or {}).items()}


def outdated(root: Path) -> list[str]:
    """Proof that was made with other code than the one that is here."""
    kept, found = read_kept(root), []
    runs = {
        path.parent.name: json.loads(path.read_text(encoding="utf-8"))
        for path in sorted((root / "docs" / "evidence").glob("*/run.json"))
    }
    for id_, run in runs.items():
        made_with = run["commit"]
        if id_ in kept:
            if not kept[id_]:
                found.append(f"{id_}: {KEPT} gives no reason")
            continue
        on_the_page = any(word in run.get("command", ()) for word in ON_THE_PAGE)
        leave_out = () if on_the_page else [f":(exclude){path}" for path in SHOWN]
        diff = ["git", "diff", "--quiet", f"-I{VERSION}", made_with, "HEAD", "--"]
        diff += [*CODE, *leave_out]
        if " " in made_with or subprocess.run(diff, cwd=root, capture_output=True).returncode:
            found.append(f"{id_}: made with other code, {made_with}")
    return found + [f"{id_}: in {KEPT}, but there is no such proof" for id_ in kept - runs.keys()]


def render(
    requirements: list[Requirement], commit_name: str, kept: Mapping[str, str] | None = None
) -> str:
    results = [r.result for r in requirements]
    lines = [
        "# Verification",
        "",
        "Generated by `make page` from `requirements.md`, `tasks.md`, the test results and"
        " `docs/evidence/`. Do not edit.",
        "",
        f"Tests ran on commit: {commit_name}",
        "",
        f"{len(results)} requirements: {results.count('passed')} passed,"
        f" {results.count('in progress')} in progress, {results.count('open')} open,"
        f" {sum(r.startswith('**') for r in results)} with a problem.",
        "",
        "*Passed* means that every task covering the requirement is done and the proof is there."
        " *In progress* means that some proof exists, but a task is still open.",
    ]
    section = ""
    for r in requirements:
        if r.section != section:
            section = r.section
            lines += [
                "",
                f"## {section}",
                "",
                "| ID | Requirement | Task | Test | Proof | Result | Commit of the proof |",
                "|---|---|---|---|---|---|---|",
            ]
        tests = "<br>".join(f"`{name.rsplit('/', 1)[-1]}`" for name in sorted(r.tests))
        proof = [f"[{run['id']}](evidence/{run['id']}/{run['output']})" for run in r.proof]
        if r.manual:
            proof.append(f"manual: {r.manual['check']}")
        commits = "<br>".join(sorted({f"`{run['commit']}`" for run in r.proof}))
        text = r.text.replace("|", "\\|")
        lines.append(
            f"| {r.id} | {text} | {', '.join(r.tasks)} | {tests} | {'<br>'.join(proof)}"
            f" | {r.result} | {commits} |"
        )
    if kept:
        lines += ["", "## Proof that was not made again for the release", "", "| Proof | Why |"]
        lines += ["|---|---|"]
        lines += [f"| [{id_}](evidence/{id_}/) | {reason} |" for id_, reason in kept.items()]
    return "\n".join(lines) + "\n"


def without_commit(page: str) -> str:
    return re.sub(r"^Tests ran on commit: .*$", "", page, flags=re.MULTILINE)


def main() -> int:
    parser = argparse.ArgumentParser(description="Show which requirement is proven by what.")
    parser.add_argument("--check", action="store_true", help="write nothing, fail on a gap")
    parser.add_argument("--final", action="store_true", help="also fail on open requirements")
    args = parser.parse_args()

    requirements, problems = collect(ROOT)
    problems += gaps(requirements, final=args.final)
    if args.final:
        problems += outdated(ROOT)
    page = render(requirements, commit(), read_kept(ROOT))
    path = ROOT / PAGE
    if not (args.check or args.final):
        path.write_text(page, encoding="utf-8")
        print(f"wrote {PAGE}")
    elif not path.is_file() or without_commit(path.read_text("utf-8")) != without_commit(page):
        problems.append(f"{PAGE} is out of date; run `make page` and commit it")
    for problem in problems:
        print(f"problem: {problem}")
    return int(bool(problems))


if __name__ == "__main__":
    sys.exit(main())
