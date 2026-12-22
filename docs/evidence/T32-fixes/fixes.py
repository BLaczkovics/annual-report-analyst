"""Shows from the history that fixes started with a failing test.

    uv run python docs/evidence/T32-fixes/fixes.py

Every commit that announces a failing test is checked out in a copy, and the test files it changed
are run. Then the commits after it are tried in order until the tests that failed pass.
Takes some minutes and changes nothing in the project.
"""

import os
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from queue import Queue

from tools.repo import ROOT

COPIES = 10
LATER = 12  # commits to try after the failing one
# A commit that changes none of these cannot make a test pass.
CODE = (":!docs/evidence", ":!docs/verification.md")


def git(*args: str, cwd: Path = ROOT) -> str:
    done = subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True)
    return done.stdout.strip()


def outcomes(copy: Path, commit: str, files: list[str]) -> dict[str, bool]:
    """Test -> passed. A file that cannot be loaded counts as one failed test."""
    git("checkout", "--quiet", "--force", commit, cwd=copy)
    there = [name for name in files if (copy / name).exists()]
    if not there:
        return {}
    report = copy.with_suffix(".xml")
    report.unlink(missing_ok=True)
    subprocess.run(
        [sys.executable, "-m", "pytest", "-q", f"--junitxml={report}", *there],
        cwd=copy,
        env=os.environ | {"PYTHONPATH": f"{copy / 'src'}:{copy}", "LLM_MODE": "replay"},
        capture_output=True,
        timeout=600,
    )
    found = {}
    for case in ET.parse(report).iter("testcase"):
        if case.find("skipped") is None:
            name = f"{case.get('classname')}::{case.get('name')}".lstrip(":")
            found[name] = case.find("failure") is None and case.find("error") is None
    return found


def follow(copies: "Queue[Path]", commits: list[str], commit: str) -> tuple[int, str, str]:
    """How many tests failed, the commit from which they pass, and what is left to say."""
    changed = git("show", "--format=", "--name-only", "--diff-filter=AM", commit, "--", "tests")
    files = [name for name in changed.splitlines() if Path(name).name.startswith("test_")]
    copy = copies.get()
    try:
        failed = {name for name, passed in outcomes(copy, commit, files).items() if not passed}
        if not failed:
            return 0, "", "no test failed here"
        unloaded = {name for name in failed if "::" not in name}
        after = commits[commits.index(commit) + 1 :]
        code = [c for c in after if git("show", "--format=", "--name-only", c, "--", *CODE)]
        for later in [*code[:LATER], commits[-1]]:
            now = outcomes(copy, later, files)
            gone = failed - unloaded - now.keys()
            # What cannot be looked up by its name needs all tests of the files to pass.
            needed = now.keys() if unloaded or gone else failed
            if now and all(now[name] for name in needed):
                notes = [f"{len(unloaded)} of them whole files that need new code"] * bool(unloaded)
                notes += [f"{len(gone)} renamed or removed since"] * bool(gone)
                return len(failed), later, ", ".join(notes)
        return len(failed), "", "still fails"
    finally:
        copies.put(copy)


def main() -> int:
    commits = git("log", "--reverse", "--no-merges", "--format=%h").splitlines()
    titles = dict(
        line.split(" ", 1) for line in git("log", "--no-merges", "--format=%h %s").splitlines()
    )
    announced = [c for c in commits if "failing test" in titles[c].lower()]
    with tempfile.TemporaryDirectory() as folder, ThreadPoolExecutor(COPIES) as pool:
        copies: Queue[Path] = Queue()
        for number in range(COPIES):
            copy = Path(folder, str(number))
            git("clone", "--quiet", "--shared", "--no-checkout", str(ROOT), str(copy))
            copies.put(copy)
        results = list(pool.map(lambda c: follow(copies, commits, c), announced))
    shown = [bool(failed and later) for failed, later, _ in results]
    print(
        f"{len(announced)} commits announce a failing test."
        f" In {sum(shown)} of them tests failed that pass in a later commit.\n"
    )
    print("| Commit | What the test asks for | Failed | Pass from | Note |\n|---|---|---|---|---|")
    for commit, (failed, later, note) in zip(announced, results, strict=True):
        print(f"| `{commit}` | {titles[commit]} | {failed} | {later and f'`{later}`'} | {note} |")
    return 0 if all(shown) else 1


if __name__ == "__main__":
    sys.exit(main())
