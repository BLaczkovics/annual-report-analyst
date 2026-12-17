"""Paths and the state of the checkout, shared by the tools."""

import subprocess
from pathlib import Path

ROOT = Path(__file__).parents[1]
GENERATED = ("docs/verification.md", "docs/evidence")


def commit(root: Path = ROOT) -> str:
    """Return the current commit, and say so if the files differ from it.

    Generated proof does not count as a difference: it is written after the commit it describes.
    """

    def git(*args: str) -> str:
        return subprocess.run(
            ["git", *args], cwd=root, check=True, capture_output=True, text=True
        ).stdout.strip()

    changed = git("status", "--porcelain", "--", ".", *(f":!{path}" for path in GENERATED))
    return git("rev-parse", "--short=7", "HEAD") + (" with uncommitted changes" if changed else "")
