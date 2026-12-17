"""The app never reaches the code or the libraries that only ingestion and evaluation use."""

import ast
import re
from pathlib import Path

import pytest
import yaml

APP = Path(__file__).parents[2] / "src" / "analyst"
FORBIDDEN = {"ingest", "evaluation", "arelle", "docling", "pdfplumber", "torch"}


def forbidden_imports(folder: Path) -> list[str]:
    """List every import of a forbidden package, also inside functions and by name."""
    found = []
    for path in sorted(folder.rglob("*.py")):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            names: list[str] = []
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.level == 0:
                names = [node.module or ""]
            elif isinstance(node, ast.Call) and node.args:
                called = ast.unparse(node.func).rsplit(".", 1)[-1]
                first = node.args[0]
                if called in {"import_module", "__import__"} and isinstance(first, ast.Constant):
                    names = [str(first.value)]
            found += [f"{path.name}: {n}" for n in names if n.split(".")[0] in FORBIDDEN]
    return found


@pytest.mark.req("WW-4", "PK-3")
def test_app_imports_nothing_forbidden() -> None:
    assert list(APP.rglob("*.py")), "no app code found, so the rule would check nothing"
    assert forbidden_imports(APP) == []


@pytest.mark.req("WW-4")
@pytest.mark.parametrize(
    "line",
    [
        "import evaluation.xbrl",
        "from ingest import checks",
        "from arelle.api import Session",
        "def late():\n    import docling",
        "import importlib\nimportlib.import_module('evaluation.xbrl')",
    ],
)
def test_rule_notices_a_violation(tmp_path: Path, line: str) -> None:
    (tmp_path / "module.py").write_text(line, encoding="utf-8")
    assert len(forbidden_imports(tmp_path)) == 1


def test_rule_allows_similar_names(tmp_path: Path) -> None:
    (tmp_path / "module.py").write_text("from analyst import ingested\nimport json")
    assert forbidden_imports(tmp_path) == []


@pytest.mark.req("WW-5")
def test_ci_runs_every_check_on_a_machine_without_gpu() -> None:
    root = Path(__file__).parents[2]
    job = yaml.safe_load((root / ".github" / "workflows" / "ci.yml").read_text())["jobs"]["check"]
    assert job["runs-on"] == "ubuntu-24.04"  # GitHub's standard machine has no GPU
    assert "make check" in [step.get("run") for step in job["steps"]]
    makefile = (root / "Makefile").read_text(encoding="utf-8")
    assert "check: lint types test proof" in makefile


@pytest.mark.req("PK-5")
def test_versions_are_locked_and_ci_steps_pinned() -> None:
    root = Path(__file__).parents[2]
    assert (root / "uv.lock").is_file()
    for line in (root / "Makefile").read_text(encoding="utf-8").splitlines():
        assert "uv run" not in line or "--locked" in line
    workflow = (root / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    for action in re.findall(r"uses: (\S+)", workflow):
        assert re.fullmatch(r"[\w-]+/[\w-]+@[0-9a-f]{40}", action), action
