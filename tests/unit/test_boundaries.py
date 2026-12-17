"""The app never reaches the code or the libraries that only ingestion and evaluation use."""

import ast
from pathlib import Path

import pytest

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
