"""The README: its links and commands exist, and its results are those of the results files."""

import re
import tomllib
from collections import Counter, defaultdict
from collections.abc import Sequence
from itertools import product
from statistics import median

import pytest

from evaluation.load import percentile, read_rows
from evaluation.score import RESULTS, read_answers, read_failures, read_points, score
from tools.guide import broken_links, commands, wrong_commands
from tools.repo import ROOT

README = ROOT / "README.md"
RUNS = (RESULTS, RESULTS / "two-slots")  # both after the last change of the rules


@pytest.fixture(scope="module")
def text() -> str:
    return README.read_text(encoding="utf-8")


def spread(values: Sequence[float], form: str = "{:g}") -> str:
    low, high = (form.format(edge) for edge in (min(values), max(values)))
    return low if low == high else f"{low} to {high}"


@pytest.fixture(scope="module")
def results() -> dict[str, list[str]]:
    """For the app and plain RAG: the lowest and the highest value of six runs on two days."""
    found: dict[str, list[str]] = {}
    for system in ("agent", "baseline"):
        figures, points, middle, longest, right = [], [], [], [], []
        for folder in RUNS:
            scores = [
                one
                for one in score(read_answers(folder), read_points(folder))
                if one.system == system
            ]
            for run in (1, 2, 3):
                some = [one for one in scores if one.run == run]
                figures.append(sum(one.found.right_pages for one in some))
                points.append(sum(one.points or 0 for one in some))
            middle.append(median(one.seconds for one in scores))
            longest.append(max(one.seconds for one in scores))
            whole = {one.question.number for one in scores}
            right.append(len(whole - {one.question.number for one in scores if not one.is_right}))
        found.setdefault("figures", []).append(spread(figures))
        found.setdefault("points", []).append(spread(points))
        found.setdefault("right", []).append(spread(right))
        found.setdefault("median", []).append(spread(middle, "{:.0f}"))
        found.setdefault("longest", []).append(spread(longest, "{:.0f}"))
        false = {one.question for one in read_failures() if one.system == system and one.untrue}
        found.setdefault("false", []).append(str(len(false)))
    return found


@pytest.mark.req("DOC-1")
def test_no_dead_link_and_no_wrong_command(text: str) -> None:
    assert list(broken_links(text, ROOT)) == []
    assert wrong_commands(text) == []
    assert {"docker compose up", "docker compose up replay", "cp docker/gpu.env .env"} <= {
        *commands(text)
    }


@pytest.mark.req("DOC-1")
def test_hungarian_summary_comes_first_and_every_part_is_there(text: str) -> None:
    parts = re.findall(r"^## (.+)$", text, re.M)
    assert parts[0] == "Röviden magyarul"
    for part in (
        "The problem",
        "Start it",
        "How it works",
        "Design decisions",
        "Results",
        "Known limits",
        "Next steps",
    ):
        assert part in parts


@pytest.mark.req("DOC-1")
def test_scores_are_those_of_the_evaluation(text: str, results: dict[str, list[str]]) -> None:
    for name, most, key in (
        ("Figures right, with a page that proves them", "49", "figures"),
        ("Points for the explanation, by hand", "40", "points"),
        ("Questions fully right in all runs of a day", "20", "right"),
        ("Questions with a false statement about the reports", "20", "false"),
        ("Seconds for an answer, median", "", "median"),
        ("Seconds for an answer, longest", "", "longest"),
    ):
        assert f"| {name} | {most} | {' | '.join(results[key])} |".replace("|  |", "| |") in text


@pytest.mark.req("DOC-1")
def test_causes_are_those_that_were_counted(text: str) -> None:
    """How many questions each cause touches, as in the list of failures."""
    touched = Counter(
        cause for one in read_failures() if one.system == "agent" for cause in set(one.causes)
    )
    assert touched.most_common(2) == [("writing", 13), ("search", 8)]
    assert "in 13 of the 20 questions the model left out, misread or invented something" in text
    assert "in 8 the search missed a passage" in text
    assert "most frequent cause" not in text


@pytest.mark.req("DOC-1")
def test_answers_from_the_statements_alone_are_counted_apart(text: str) -> None:
    """The kind of a question does not say it: two comparisons had to be searched in the text."""
    found: dict[tuple[str, bool], list[float]] = defaultdict(list)
    needed: dict[bool, set[int]] = defaultdict(set)
    for folder in RUNS:
        answers = read_answers(folder)
        searched = {
            answer["question"]
            for answer in answers
            if answer["system"] == "agent" and "research: " in str(answer["steps"])
        }
        scores = score(answers, read_points(folder))
        for system, run, is_searched in product(("agent", "baseline"), (1, 2, 3), (True, False)):
            some = [
                one
                for one in scores
                if (one.system, one.run) == (system, run)
                and (one.question.number in searched) == is_searched
            ]
            found[system, is_searched].append(sum(one.found.right_pages for one in some))
            needed[is_searched].add(sum(len(one.found.needed) for one in some))
    assert needed == {True: {37}, False: {12}}
    app, plain = spread(found["agent", False]), spread(found["baseline", False])
    assert f"{app} of 12 figures against {plain}" in text
    app, plain = spread(found["agent", True]), spread(found["baseline", True])
    assert f"{app} of 37 against {plain}" in text


@pytest.mark.req("DOC-1")
def test_answers_that_are_fully_right_are_explained(text: str) -> None:
    for folder in RUNS:
        for system, without_answer, in_all in (("agent", 4, 5), ("baseline", 3, 3)):
            scores = [
                one
                for one in score(read_answers(folder), read_points(folder))
                if one.system == system
            ]
            wrong = {one.question.number for one in scores if not one.is_right}
            right = {
                one.question.number: one.question.in_reports
                for one in scores
                if one.question.number not in wrong
            }
            assert len(right) == in_all
            assert sum(value == "no" for value in right.values()) == without_answer
    assert "Four of the app's 5, and all 3 of plain RAG, rightly say that the reports" in text
    assert "ebből 4 helyesen azt jelezte" in text.split("\n## ")[1]


@pytest.mark.req("DOC-1")
def test_hungarian_summary_has_the_same_scores(text: str, results: dict[str, list[str]]) -> None:
    summary = text.split("\n## ")[1]
    for key in ("figures", "points"):
        for value in results[key]:
            assert value.replace(" to ", "-") in summary


@pytest.mark.req("DOC-1")
def test_times_are_those_of_the_load_test(text: str) -> None:
    before, after = (read_rows(RESULTS / name) for name in ("load", "load-two-slots"))
    for level in (1, 2, 4):
        old, new = (
            [row.seconds for row in rows if row.level == level and row.number <= 50]
            for rows in (before, after)
        )
        cells = [percentile(old, 50), percentile(new, 50), percentile(new, 95), max(new)]
        assert f"| {level} | {' | '.join(f'{cell:.1f}' for cell in cells)} |" in text
    writing = sum(call.writing for row in before if row.level == 1 for call in row.calls)
    share = writing / sum(row.seconds for row in before if row.level == 1)
    assert f"writes for {share:.0%} of the time" in text


@pytest.mark.req("DOC-1", "MD-5")
def test_other_numbers_have_their_source(text: str) -> None:
    evidence = ROOT / "docs/evidence"
    assert "all 1,160 figures" in text, "counted in test_extraction.py"
    sums = (evidence / "T26-sums/sums.md").read_text(encoding="utf-8")
    assert "| 20 | 13 |" in sums
    assert "13 of 20" in text
    assert "hosted" in text, "what a model on one's own machine costs, and what it gives"


@pytest.mark.req("DOC-1", "PK-4")
def test_sizes_and_times_without_a_graphics_card_are_as_measured(text: str) -> None:
    measured = (ROOT / "docs/evidence/T30/first-start.txt").read_text(encoding="utf-8")
    sizes = {
        name: float(value) for name, value in re.findall(r"^([\w ]+): ([\d.]+)$", measured, re.M)
    }
    assert f"the image of the app ({sizes['image of the app']} GB)" in text
    assert f"Ollama ({sizes['image of Ollama']} GB on disk)" in text
    assert f"| {sum(sizes.values()):.1f} GB |" in text
    seconds = {kind: int(value) for kind, value in re.findall(r"^(\w+): (\d+) s", measured, re.M)}
    low, high = sorted((seconds["figure"], seconds["change"]))
    # The lower one to the nearest ten seconds: 19 is not "10". The higher one to the next ten.
    said = f"about {round(low, -1)} to {-(-high // 10) * 10} seconds for a figure or a change"
    assert said in text
    assert f"about {seconds['reason'] / 60:.0f} minutes for a question with a reason" in text


@pytest.mark.req("PK-6")
def test_first_start_takes_as_long_as_it_did_from_a_fresh_clone(text: str) -> None:
    seconds = {}
    for mode in ("replay", "cpu", "gpu"):
        log = (ROOT / f"docs/evidence/AC-10-{mode}/start.md").read_text(encoding="utf-8")
        assert "HUF 8,193,438 million" in log
        seconds[mode] = int(re.findall(r"first answer: (\d+) s after the start", log)[0])
    assert f"the quick look answered after {seconds['replay'] / 60:.1f} minutes" in text
    assert f"The full app answered after {seconds['cpu'] / 60:.0f} minutes on the" in text
    assert f"and after {seconds['gpu'] / 60:.0f} on the [graphics card]" in text


@pytest.mark.req("DOC-1")
def test_licence_is_the_same_everywhere_and_leaves_the_reports_out(text: str) -> None:
    licence = (ROOT / "LICENSE").read_text(encoding="utf-8")
    assert licence.startswith("MIT License\n")
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    assert project["license"] == "MIT"
    part = text.split("\n## License\n")[1]
    assert "[MIT license](LICENSE)" in part
    assert "does not cover" in part
    for folder in ("data/", "tests/recordings/", "evaluation/", "docs/evidence/"):
        assert f"`{folder}`" in part, "holds words or pictures of the reports"


@pytest.mark.req("DOC-1")
def test_next_steps_are_the_first_three_improvements(text: str) -> None:
    rows = (ROOT / "docs/improvements.md").read_text(encoding="utf-8").splitlines()
    names = [row.split(" | ")[1] for row in rows if re.match(r"\| \d+ \|", row)][:3]
    steps = text.split("## Next steps")[1]
    places = [steps.index(name) for name in names]
    assert places == sorted(places)
