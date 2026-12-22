"""The user guide: a stranger can follow every link and every command."""

import pytest

from tools.guide import GUIDE, broken_links, commands, problems, unnamed
from tools.repo import ROOT

GOOD = """# Guide

## Do it

**What it does.** Something.

**How to operate it.** Run `docker compose up`, or read [below](#read-more-2).

```bash
make check
```

**What you should see.** A page.

**Proof.** `tests/unit/test_guide.py`

## Read more (2)

**What it does.** Something.

**How to operate it.** Nothing.

**What you should see.** Nothing.

**Proof.** [The design](../design.md#9-ui)
"""


@pytest.mark.req("DOC-2")
def test_guide_has_no_dead_link_or_command() -> None:
    text = (ROOT / GUIDE).read_text(encoding="utf-8")
    assert problems(text) == []
    assert len(commands(text)) > 15


@pytest.mark.req("DOC-2")
@pytest.mark.parametrize("name", ["design.md", "requirements.md", "docs/users.md"])
def test_other_documents_have_no_dead_links(name: str) -> None:
    path = ROOT / name
    assert list(broken_links(path.read_text(encoding="utf-8"), path.parent)) == []


@pytest.mark.req("DOC-2")
def test_every_program_is_in_the_guide() -> None:
    assert unnamed((ROOT / GUIDE).read_text(encoding="utf-8")) == []


def test_program_that_is_only_mentioned_counts_as_missing() -> None:
    text = "```bash\nmake check\n```\nThe module tools.trace prints the steps."
    assert "tools.trace" in unnamed(text)
    assert "tools.trace" not in unnamed(text.replace("make check", "uv run python -m tools.trace"))


def test_profile_of_a_service_is_known() -> None:
    assert problems(GOOD.replace("docker compose up", "docker compose --profile replay down")) == []


@pytest.mark.req("DOC-1")
def test_getting_the_repository_is_a_known_command() -> None:
    address = "https://github.com/BLaczkovics/annual-report-analyst"
    good = GOOD.replace("make check", f"git clone {address}.git\ncd annual-report-analyst")
    assert problems(good) == []
    assert problems(good.replace("cd annual", "cd other-annual")) != []
    assert problems(good.replace("BLaczkovics", "someone")) != []


def test_right_guide_has_no_problem() -> None:
    assert problems(GOOD) == []
    assert commands(GOOD) == ["make check", "docker compose up"]


@pytest.mark.req("DOC-2")
@pytest.mark.parametrize(
    ("old", "new", "said"),
    [
        ("**What you should see.** A page.\n\n", "", "Do it: needs these parts"),
        ("../design.md#9-ui", "../gone.md", "no such file: ../gone.md"),
        ("../design.md#9-ui", "../design.md#gone", "no such heading: ../design.md#gone"),
        ("#read-more-2", "#gone", "no such heading: #gone"),
        ("tests/unit/test_guide.py", "tests/unit/gone.py", "no such file: tests/unit/gone.py"),
        ("make check", "make gone", "no such target: gone"),
        ("make check", "npm start", "not a command"),
        ("make check", "GONE=1 make check", "nothing reads GONE"),
        ("make check", "RERANKER_PATH=a docker compose up", "nothing reads RERANKER_PATH"),
        ("make check", "MODE=replay docker compose up", "nothing reads MODE"),
        ("make check", "OLLAMA_KEEP_ALIVE=1 docker compose up", "nothing reads OLLAMA_KEEP_ALIVE"),
        ("make check", "docker compose up --gone", "no such option: --gone"),
        ("make check", "docker compose run --gone ingest", "no such option: --gone"),
        ("make check", "LLM_MODE=live uv run python -m evaluation.search", "needs the model"),
        ("make check", "APP_PORT=1 uv run python -m tools.guide", "nothing reads APP_PORT"),
        ("make check", "docker compose exec gone ollama list", "no such service: gone"),
        ("make check", "docker compose", "not a command"),
        ("make check", "docker compose exec", "no such service"),
        ("make check", "uv run", "not a command"),
        ("make check", "uv run python -m", "not a command"),
        ("make check", "cp gone.env .env", "no such file: gone.env"),
        ("make check", "uv sync --group gone", "no such group: gone"),
        ("make check", "uv run python -m evaluation.gone", "no such module: evaluation.gone"),
        ("make check", "uv run python -m tools.guide --gone", "no such option: --gone"),
        ("make check", "uv run pytest -k gone_and_lost", "no such test"),
        ("make check", "docker compose run --rm gone", "no such service: gone"),
        ("make check", "docker compose stop gone", "no such service: gone"),
        ("make check", "docker compose run --rm ingest --gone", "no such option: --gone"),
        ("make check", "docker compose run --rm evaluate evaluation.gone", "no such module"),
        ("make check", "docker compose run --rm evaluate", "names no module"),
        ("make check", "docker compose --profile gone down", "no such profile: gone"),
        ("make check", "uv run python -m evaluation.search", "needs the model"),
    ],
)
def test_every_kind_of_fault_is_found(old: str, new: str, said: str) -> None:
    text = GOOD.replace(old, new)
    if said == "no such test":
        text = text.replace("gone_and_lost", "gone" + "_for_good")  # this file names the other
    assert text != GOOD
    (found,) = problems(text)
    assert said in found


@pytest.mark.req("DOC-2")
def test_command_with_recorded_answers_needs_no_model() -> None:
    command = "LLM_MODE=replay uv run python -m evaluation.plans evaluation"
    assert problems(GOOD.replace("make check", command)) == []
