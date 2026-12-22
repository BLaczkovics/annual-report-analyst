"""Figures and pages are scored by code. These are answers known to be right or wrong."""

from pathlib import Path

import pytest

from evaluation.questions import Question, load
from evaluation.score import (
    FIRST,
    RESULTS,
    Failure,
    Points,
    Score,
    before_and_after,
    changed,
    citations,
    compared,
    find,
    numbers,
    read_answers,
    read_failures,
    read_points,
    report,
    score,
    spread,
    unexplained,
    why,
)

QUESTIONS = {question.number: question for question in load()}
FOLDERS = pytest.mark.parametrize("folder", [FIRST, RESULTS], ids=["first", "last"])
PAGE = "(MOL annual report 2025, PDF page 254)"


def test_every_number_but_pages_and_years_of_reports_is_read() -> None:
    text = f"HUF 506,066 million, 1.36 and (32,514), 20% in 2025 {PAGE}, 84 million USD."
    found = [(str(n.value), n.scale, n.currency, n.percent) for n in numbers(text)]
    assert found == [
        ("506066", 10**6, "HUF", False),
        ("1.36", None, None, False),
        ("32514", None, None, False),
        ("20", None, None, True),
        ("2025", None, None, False),
        ("84", 10**6, "USD", False),
    ]


def test_every_page_belongs_to_the_report_named_before_it() -> None:
    text = (
        "Cash (MVM annual report 2025, PDF pages 8, 9 and 11; MVM annual report 2024, PDF page 8)."
        " Debt [MOL annual report 2025, p. 199]. Also pages 12-14."
    )
    mvm = {("mvm-2025", 8), ("mvm-2025", 9), ("mvm-2025", 11), ("mvm-2024", 8)}
    mol = {("mol-2025", 199), ("mol-2025", 12), ("mol-2025", 13), ("mol-2025", 14)}
    assert citations(text) == mvm | mol
    assert citations("See page 12.") == set(), "of which report?"


@pytest.mark.req("EV-7")
@pytest.mark.parametrize(
    ("number", "answer", "figures", "pages"),
    [
        (1, f"Net debt was HUF 506,066 million {PAGE}.", 1, 1),
        (1, f"Net debt was HUF 506.1 billion {PAGE}.", 1, 1),
        (1, f"Net debt was 506 bn HUF {PAGE}.", 1, 1),
        (1, "Net debt was HUF 506,066 million (MOL annual report 2025, PDF page 25).", 1, 0),
        (1, "Net debt was HUF 506,066 million (MVM annual report 2025, PDF page 254).", 1, 0),
        (1, "Net debt was HUF 506,066 million.", 1, 0),
        (1, f"Net debt was HUF 674,824 million {PAGE}.", 0, 0),
        (1, f"Net debt was HUF 506.066 billion or HUF 0.5 billion {PAGE}.", 1, 1),
        (1, f"Net debt was HUF 506,066 billion {PAGE}.", 0, 0),
        (1, f"Net debt was USD 506,066 million {PAGE}.", 0, 0),
        (1, f"Net debt was HUF 507 billion {PAGE}.", 0, 0),
        (1, f"Net debt was HUF 1,506,066 million {PAGE}.", 0, 0),
        (1, "No figure. The closest pages: MOL annual report 2025, PDF page 254.", 0, 0),
        # one of a group is enough, and brackets are a minus
        (9, "EBITDA 1,077,782 / interest (32,514) = 33.15 (MOL annual report 2025, p. 197)", 3, 2),
        (9, "EBITDA of HUF 1,077,782 million is 33 times the interest.", 1, 0),
        (9, "The cover is 33.2, not 33.1%.", 0, 0),
        # a sum that stands for its parts
        (12, "In all HUF 1,670,545 million (MVM annual report 2025, PDF page 142).", 3, 3),
        # small amounts need their unit
        (17, "The spread tax was USD 84 million, the CO2 tax USD 96 million.", 2, 0),
        (17, "See note 84 and 96.", 0, 0),
        # units other than money
        (16, "Above 3, below 4.5, at most 20% (MVM annual report 2025, PDF page 111).", 3, 3),
        (16, "Above 3.0x and below 4.50.", 2, 0),
        (10, "The margin was USD 7.6 per barrel and EUR 173 per ton.", 2, 0),
    ],
)
def test_figures_and_pages_of_known_answers(
    number: int, answer: str, figures: int, pages: int
) -> None:
    found = find(QUESTIONS[number], answer)
    assert (found.right, found.right_pages) == (figures, pages)


@pytest.mark.req("EV-7")
@pytest.mark.parametrize("question", QUESTIONS.values(), ids=lambda q: f"q{q.number}")
def test_the_expected_answer_gets_every_point(question: Question) -> None:
    """Every scored figure is found in the words of the question file, with its page."""
    titles = {
        f"{c}-{y}": f"{c.upper()} annual report {y}" for c in ("mol", "mvm") for y in (2024, 2025)
    }
    lines = []
    for figure in question.figures:
        if figure.needed:
            unit = "" if figure.unit in ("ratio", "%") else f" {figure.unit}"
            currency, _, scale = figure.unit.partition(" ")
            amount = (
                f"{currency} {figure.value} {scale}"
                if scale in ("million", "billion")
                else f"{figure.value}{unit}"
            )
            from_ = figure if figure.places else None
            pages = [*from_.where()] if from_ else []
            where = "; ".join(f"{titles[report]}, PDF page {page}" for report, page in pages)
            lines.append(f"{figure.what}: {amount} ({where})")
    found = find(question, "\n".join(lines))
    assert all(found.needed.values()), found
    printed = {f.any_of or f.id for f in question.figures if f.needed and f.places}
    assert all(found.pages[name] for name in printed)


@pytest.mark.req("EV-7")
@pytest.mark.parametrize(
    ("change", "is_right"),
    [
        ("Payables moved by -97,416", True),
        ("Payables fell by 97,416", True),
        ("Payables moved by (97,416)", True),
        ("Payables rose by +97,416", False),
        ("Inventories moved by +95,572", True),
    ],
)
def test_plus_before_a_figure_that_is_printed_with_a_minus_is_wrong(
    change: str, is_right: bool
) -> None:
    """Found on 21 December, when the answers were read: an answer turned the change around."""
    found = find(QUESTIONS[15], f"{change} million (MVM annual report 2025, PDF page 219).")
    assert (found.right, found.right_pages) == (is_right, is_right)


def entry(run: int, answer: str, system: str = "agent", loaded: bool = False) -> dict[str, object]:
    times = {"seconds": 2.0 * run, "loaded_again": loaded}
    return {"system": system, "run": run, "question": 1, "answer": answer} | times


def read(run: int, points: int, system: str = "agent") -> Points:
    values = {
        "system": system,
        "run": run,
        "question": 1,
        "points": points,
        "judges": (points,) * 3,
    }
    return Points.model_validate(values | {"reason": "by the rubric"})


RIGHT = f"Net debt was HUF 506,066 million {PAGE}."


@pytest.mark.req("EV-8")
def test_result_is_a_range_and_changed_questions_are_named() -> None:
    answers = [entry(1, RIGHT), entry(2, "Not found."), entry(3, RIGHT)]
    answers += [entry(run, "Not found.", "baseline") for run in (1, 2, 3)]
    points = [read(1, 2), read(2, 0), read(3, 2), *(read(run, 0, "baseline") for run in (1, 2, 3))]
    scores = score(answers, points)
    assert [one.is_right for one in scores] == [True, False, True, False, False, False]
    assert changed(scores, "agent") == [1]
    assert changed(scores, "baseline") == []
    text = "\n".join(report(scores))
    assert "| Figures | 1 | 0 to 1 | 0 |" in text
    assert "| Points for the explanation | 2 | 0 to 2 | 0 |" in text
    assert "| 1 | 1 | 1 1 2 / 0 0 0 / 1 1 2 | 0 0 0 / 0 0 0 / 0 0 0 |" in text
    assert "| agent | 4.0 | 6.0 |" in text
    assert "no points yet" not in text


@pytest.mark.req("EV-8")
def test_run_in_which_a_model_was_loaded_again_does_not_count() -> None:
    with pytest.raises(ValueError, match="loaded again"):
        score([entry(1, RIGHT, loaded=True)], [])


@pytest.mark.req("EV-7")
def test_answer_nobody_has_scored_is_not_called_right() -> None:
    scores = score([entry(1, RIGHT)], [])
    assert not scores[0].is_right
    assert "1 of 1 explanations have no points yet" in "\n".join(report(scores))


@pytest.mark.req("EV-8")
def test_first_evaluation_stands_beside_the_last_one() -> None:
    def three(answer: str, points: int) -> list[Score]:
        entries = [entry(run, answer) for run in (1, 2, 3)]
        entries += [entry(run, "Not found.", "baseline") for run in (1, 2, 3)]
        given = [read(run, points) for run in (1, 2, 3)]
        return score(entries, [*given, *(read(run, 0, "baseline") for run in (1, 2, 3))])

    text = "\n".join(before_and_after(three("Not found.", 0), three(RIGHT, 2)))
    assert "| Figures | 1 | 0 | 1 | 0 | 0 |" in text
    assert "| Points for the explanation | 2 | 0 | 2 | 0 | 0 |" in text
    assert "| Seconds for an answer, longest | | 6.0 | 6.0 |" in text


def test_first_evaluation_is_what_the_report_says() -> None:
    """The first result may not change when the scoring does."""
    scores = score(read_answers(FIRST), read_points(FIRST))
    text = "\n".join(report(scores))
    assert "| Figures | 49 | 19 | 14 |" in text
    assert "| Points for the explanation | 40 | 13 | 11 |" in text


def test_spread() -> None:
    assert (spread([3, 3, 3]), spread([2, 5, 4])) == ("3", "2 to 5")


@pytest.mark.req("EV-8")
@FOLDERS
def test_every_stored_answer_that_is_not_right_has_a_cause(folder: Path) -> None:
    scores = score(read_answers(folder), read_points(folder))
    assert len(scores) == 120
    failures = read_failures(folder)
    assert unexplained(scores, failures) == set()
    assert len({(one.system, one.question) for one in failures}) == len(failures), "one entry each"


def test_causes_and_false_statements_are_counted() -> None:
    failures = [
        Failure(system="agent", question=1, causes=["search", "writing"], what="No table."),
        Failure(system="baseline", question=1, causes=["search"], what="-", untrue="Says 5, is 6."),
    ]
    text = "\n".join(why(failures))
    assert "| search | 1 | 1 |" in text
    assert "| writing | 1 | 0 |" in text
    assert "false statement: agent 0, baseline 1" in text
    assert unexplained(score([entry(1, RIGHT)], [read(1, 1)]), []) == {("agent", 1)}
    assert unexplained(score([entry(1, RIGHT)], [read(1, 2)]), []) == set()


@pytest.mark.req("EV-7")
def test_points_by_hand_count_and_the_judges_are_shown_beside_them() -> None:
    points = [read(run, 2).model_copy(update={"judges": (0, 1, 1)}) for run in (1, 2, 3)]
    scores = score([entry(run, RIGHT) for run in (1, 2, 3)], points)
    assert [one.points for one in scores] == [2, 2, 2]
    text = "\n".join(compared(points))
    assert "| By hand, these count | 2 | 0 |" in text
    assert "| Judges, the middle of three | 1 | 0 |" in text
    assert "The same for 0 of 1 different answers" in text
    assert "| 1 | agent | 2 | 1 |" in text


@pytest.mark.req("EV-7")
@pytest.mark.req("LT-5")
def test_answers_with_two_slots_are_scored_as_the_load_test_says() -> None:
    folder = RESULTS / "two-slots"
    points = read_points(folder)
    answers = read_answers(folder)
    given = {(p.system, p.run, p.question) for p in points}
    assert given == {(e["system"], e["run"], e["question"]) for e in answers}
    assert all(p.reason for p in points)
    lines = [*report(score(answers, points))]
    assert "| Figures with a page that proves them | 49 | 24 | 15 |" in lines
    assert "| Points for the explanation | 40 | 16 to 17 | 10 |" in lines


@FOLDERS
def test_every_stored_answer_has_points_and_a_reason(folder: Path) -> None:
    points = read_points(folder)
    given = {(p.system, p.run, p.question) for p in points if p.reason}
    assert given == {(e["system"], e["run"], e["question"]) for e in read_answers(folder)}
    assert len(points) == len(given)


@pytest.mark.req("EV-7")
@pytest.mark.parametrize(
    ("number", "answer", "figures", "pages"),
    [
        # the sign stands before the currency
        (15, "Payables +HUF 97,416 million (MVM annual report 2025, PDF page 219).", 0, 0),
        # a figure that is no amount of money needs its own currency, and no scale word
        (16, "EBITDA grew 4.5 billion.", 0, 0),
        (16, "There are 3 loans.\n3. Levels are given on PDF page 111.", 1, 0),
        (16, "1. First\n2. Second\n3. Third", 0, 0),
        (10, "EUR 7.6 per barrel and HUF 173 per ton.", 0, 0),
        (10, "Crude processing was 14.6 million tons.", 1, 0),
        # ordinary ways to write an amount
        (1, "Net debt was HUF 506.1bn.", 1, 0),
        (1, "MOL annual report 2025, PDF page 254, 506,066 million HUF.", 1, 1),
        (4, "Within a month HUF 63,219 million, later HUF 0.586 trillion.", 2, 0),
        (16, "at most 20 per cent", 1, 0),
        # calculated, as the note of question 13 allows
        (13, "EBITDA was HUF 1,077,782 million (MOL annual report 2025, PDF page 197).", 1, 1),
    ],
)
def test_forms_the_review_tried(number: int, answer: str, figures: int, pages: int) -> None:
    found = find(QUESTIONS[number], answer)
    assert (found.right, found.right_pages) == (figures, pages)


@pytest.mark.parametrize(
    "pages",
    ["pages 250-252, 254", "pages 250 & 254", "p254", "pages 199,254,255", "PDF page 254, 12"],
)
def test_forms_of_pages(pages: str) -> None:
    assert ("mol-2025", 254) in citations(f"MOL annual report 2025, {pages}")
    assert ("mol-2025", 254) in citations(f"MOL 2025 annual report, {pages}")


@pytest.mark.req("EV-4")
@pytest.mark.parametrize(("number", "is_right"), [(5, True), (1, False)])
def test_saying_that_the_reports_do_not_state_it_is_right_if_they_do_not(
    number: int, is_right: bool
) -> None:
    """The rule in the header of questions.yaml. Such an answer has 1 point by its rubric."""
    answer = entry(1, RIGHT) | {"question": number}
    points = read(1, 1).model_copy(update={"question": number})
    assert score([answer], [points])[0].is_right is is_right
