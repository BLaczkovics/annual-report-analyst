"""The verification page is honest: no requirement counts as met without proof."""

import json
import subprocess
from pathlib import Path
from typing import Any

import pytest

from tools.repo import commit
from tools.verification import (
    collect,
    gaps,
    outdated,
    read_kept,
    read_requirements,
    read_tasks,
    render,
)

REQUIREMENTS = """## 1. Part one
- **AA-1** The first rule. More text.
- **AA-2** The second rule.
"""


class Project:
    """A small repository with two requirements, of which AA-1 belongs to a finished task."""

    def __init__(self, root: Path) -> None:
        self.root = root
        (root / ".build").mkdir()
        (root / "docs" / "evidence").mkdir(parents=True)
        (root / "requirements.md").write_text(REQUIREMENTS)
        self.tasks("- **Status:** done")
        self.tests()

    def tasks(self, status: str, second: str = "AA-2") -> None:
        (self.root / "tasks.md").write_text(
            f"### T01 One\n- **Covers:** AA-1 · **Goals:** G01\n{status}\n"
            f"### T02 Two\n- **Covers:** {second} · **Goals:** G01\n"
        )

    def tests(self, *tests: tuple[str, str, str], complete: bool = True) -> None:
        entries = [{"name": n, "requirements": [r], "outcome": o} for n, r, o in tests]
        content = {"complete": complete, "tests": entries}
        (self.root / ".build" / "tests.json").write_text(json.dumps(content))

    def run(self, exit_code: int) -> None:
        folder = self.root / "docs" / "evidence" / "AC-01"
        folder.mkdir()
        run = {"id": "AC-01", "requirements": ["AA-1"], "exit_code": exit_code}
        (folder / "run.json").write_text(
            json.dumps(run | {"output": "output.txt", "commit": "abc1234"})
        )

    def manual(self, done: str) -> None:
        (self.root / "docs" / "manual-checks.yaml").write_text(
            f"AA-1:\n  check: looked at it\n  done: {done}\n"
        )

    def problems(self, final: bool = False) -> list[str]:
        requirements, problems = collect(self.root)
        return problems + gaps(requirements, final)

    def results(self) -> dict[str, str]:
        return {r.id: r.result for r in collect(self.root)[0]}


@pytest.fixture
def project(tmp_path: Path) -> Project:
    return Project(tmp_path)


@pytest.mark.req("PR-1")
def test_finished_requirement_without_proof_is_a_gap(project: Project) -> None:
    assert project.problems() == ["AA-1: T01 done, but no test, proof or manual check"]
    assert project.results() == {"AA-1": "**no proof**", "AA-2": "open"}


@pytest.mark.req("PR-1")
def test_each_kind_of_proof_closes_the_gap(project: Project) -> None:
    project.tests(("test_a", "AA-1", "passed"))
    assert project.problems() == []
    project.tests()
    project.manual("2026-12-17")
    assert project.problems() == []
    project.manual("null")
    assert project.problems() != []
    project.run(exit_code=0)
    assert project.problems() == []


@pytest.mark.req("PR-1")
def test_skipped_test_and_failed_run_are_no_proof(project: Project) -> None:
    project.tests(("test_a", "AA-1", "skipped"))
    assert project.problems() == ["AA-1: T01 done, but no test, proof or manual check"]
    project.run(exit_code=1)
    assert project.problems() == ["AA-1: a test or a stored run failed"]


@pytest.mark.req("PR-1")
def test_one_failing_case_outweighs_the_passing_ones(project: Project) -> None:
    project.tests(("test_a[1]", "AA-1", "passed"), ("test_a[2]", "AA-1", "failed"))
    assert project.results()["AA-1"] == "**failed**"


@pytest.mark.req("PR-1")
def test_requirement_without_a_task_is_a_gap(project: Project) -> None:
    project.tests(("test_a", "AA-1", "passed"))
    project.tasks("- **Status:** done", second="")
    assert project.problems() == ["AA-2: no task covers it"]


def test_unknown_requirement_and_partial_run_are_reported(project: Project) -> None:
    project.tests(("test_a", "AA-1", "passed"), ("test_b", "ZZ-9", "passed"), complete=False)
    partial, unknown = project.problems()
    assert "only a part" in partial
    assert unknown == "test_b names ZZ-9, which is not in requirements.md"


@pytest.mark.parametrize("line", ["- **Status: done**", "- **Status:** finished", "Status: done"])
def test_status_in_another_form_is_an_error(line: str) -> None:
    """It was ignored before, so five finished tasks were not checked for proof."""
    with pytest.raises(ValueError, match="T01: write the status as"):
        read_tasks(f"### T01 First\n{line}\n")


@pytest.mark.req("PR-3")
def test_proof_before_the_task_is_done_is_not_called_passed(project: Project) -> None:
    project.tasks("")
    project.tests(("test_a", "AA-1", "passed"))
    assert project.results()["AA-1"] == "in progress"
    assert project.problems() == []


def test_final_check_allows_nothing_open(project: Project) -> None:
    project.tests(("test_a", "AA-1", "passed"))
    assert project.problems(final=True) == ["AA-2: still open"]


@pytest.mark.req("PR-3")
def test_page_lists_requirement_test_proof_result_and_commit(project: Project) -> None:
    project.tests(("tests/unit/test_x.py::test_a[1]", "AA-1", "passed"))
    project.run(exit_code=0)
    page = render(collect(project.root)[0], "def5678")
    assert "Tests ran on commit: def5678" in page
    assert (
        "| AA-1 | The first rule | T01 | `test_x.py::test_a`"
        " | [AC-01](evidence/AC-01/output.txt) | passed | `abc1234` |"
    ) in page
    assert "2 requirements: 1 passed, 0 in progress, 1 open, 0 with a problem." in page


@pytest.mark.req("PR-3")
def test_commit_is_the_one_checked_out(tmp_path: Path) -> None:
    def git(*args: str) -> Any:
        identity = ["-c", "user.name=t", "-c", "user.email=t@example.org"]
        command = ["git", *identity, *args]
        return subprocess.run(command, cwd=tmp_path, check=True, capture_output=True, text=True)

    git("init", "-q")
    (tmp_path / "code.py").write_text("a = 1\n")
    git("add", ".")
    git("commit", "-qm", "first")
    head = git("rev-parse", "HEAD").stdout[:7]
    assert commit(tmp_path) == head
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "verification.md").write_text("generated")
    assert commit(tmp_path) == head, "the generated page is not a change of the code"
    (tmp_path / "code.py").write_text("a = 2\n")
    assert commit(tmp_path) == f"{head} with uncommitted changes"


@pytest.fixture
def history(tmp_path: Path) -> Any:
    """Commits a file, and returns the short name of the commit."""
    subprocess.run(["git", "init", "-q", tmp_path], check=True)

    def add(name: str) -> str:
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(path.read_text() + "more\n" if path.exists() else "first\n")
        who = ["-c", "user.name=a", "-c", "user.email=a@example.org"]
        subprocess.run(["git", "add", "."], cwd=tmp_path, check=True)
        subprocess.run(["git", *who, "commit", "-qm", name], cwd=tmp_path, check=True)
        return commit(tmp_path)

    return add


def prove(root: Path, id_: str, commit_name: str, *command: str) -> None:
    folder = root / "docs" / "evidence" / id_
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "run.json").write_text(
        json.dumps({"id": id_, "commit": commit_name, "command": command})
    )


@pytest.mark.req("PR-4")
def test_proof_of_older_code_is_outdated(tmp_path: Path, history: Any) -> None:
    prove(tmp_path, "AC-01", history("src/app.py"))
    history("docs/guide.md")
    assert outdated(tmp_path) == [], "a document changes nothing that was shown"
    history("src/app.py")
    assert [line.split(":")[0] for line in outdated(tmp_path)] == ["AC-01"]
    prove(tmp_path, "AC-01", "1234567")
    assert len(outdated(tmp_path)) == 1, "a commit that nobody has"


@pytest.mark.req("PR-4")
@pytest.mark.parametrize("file", ["src/analyst/ui/show.py", "src/analyst/workbook.py"])
def test_change_of_the_page_concerns_only_what_was_shown_on_it(
    file: str, tmp_path: Path, history: Any
) -> None:
    history("src/analyst/graph.py")
    before = history(file)
    prove(tmp_path, "AC-01", before, "uv", "run", "--with", "playwright", "python", "page.py")
    prove(tmp_path, "AC-10-cpu", before, "python", "-m", "tools.fresh", "cpu")
    prove(tmp_path, "AC-11", before, "python", "-m", "evaluation.score")
    history(file)
    assert [line.split(":")[0] for line in outdated(tmp_path)] == ["AC-01", "AC-10-cpu"]
    history("src/analyst/graph.py")
    assert len(outdated(tmp_path)) == 3, "what is behind the page concerns all"


@pytest.mark.req("PR-4")
def test_new_version_number_leaves_the_proof_as_it_was(tmp_path: Path, history: Any) -> None:
    lock = tmp_path / "uv.lock"
    lock.write_text('name = "app"\nversion = "1.0.0"\n')
    prove(tmp_path, "AC-11", history("src/app.py"), "python")
    lock.write_text('name = "app"\nversion = "1.1.0"\n')
    history("docs/guide.md")
    assert outdated(tmp_path) == []
    lock.write_text('name = "app"\nversion = "1.1.0"\nhash = "a new package"\n')
    history("docs/guide.md")
    assert len(outdated(tmp_path)) == 1


@pytest.mark.req("PR-4")
def test_proof_from_changed_files_is_outdated(tmp_path: Path, history: Any) -> None:
    prove(tmp_path, "AC-01", f"{history('src/app.py')} with uncommitted changes")
    assert len(outdated(tmp_path)) == 1


@pytest.mark.req("PR-4")
def test_older_proof_is_kept_only_with_a_reason(tmp_path: Path, history: Any) -> None:
    prove(tmp_path, "T09", history("src/app.py"))
    history("src/app.py")
    kept = tmp_path / "docs" / "evidence" / "kept.yaml"
    kept.write_text("T09: the choice was made with it\n")
    assert outdated(tmp_path) == []
    kept.write_text("T09:\nT10: is not there\n")
    assert [line.split(":")[0] for line in outdated(tmp_path)] == ["T09", "T10"]


@pytest.mark.req("PR-3", "PR-4")
def test_page_says_why_older_proof_was_kept(project: Project) -> None:
    page = render(collect(project.root)[0], "abc1234", {"T09": "the choice was made with it"})
    assert "| [T09](evidence/T09/) | the choice was made with it |" in page


@pytest.mark.req("PR-4")
def test_kept_proof_of_this_project_exists_and_has_a_reason() -> None:
    root = Path(__file__).parents[2]
    kept = read_kept(root)
    assert kept
    for id_, reason in kept.items():
        assert (root / "docs" / "evidence" / id_ / "run.json").is_file(), id_
        assert len(reason.split()) > 5, id_


@pytest.mark.req("PR-3")
def test_every_requirement_of_this_project_is_read() -> None:
    text = (Path(__file__).parents[2] / "requirements.md").read_text(encoding="utf-8")
    found = read_requirements(text)
    assert len(found) == text.count("\n- **") - text.count("\n- **Not") == len(set(found))
    assert found["GR-5"].section == "Main graph"


@pytest.mark.req("DOC-2")
def test_page_without_any_test_run_says_what_to_do(project: Project) -> None:
    """In a fresh copy of the repository it stopped with a missing file."""
    (project.root / ".build" / "tests.json").unlink(missing_ok=True)
    _, problems = collect(project.root)
    assert any("make test" in problem for problem in problems)
