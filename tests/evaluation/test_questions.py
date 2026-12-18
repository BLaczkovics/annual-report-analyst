"""The 20 questions and their expected answers, checked against the database of the app."""

import re
from decimal import Decimal
from pathlib import Path

import duckdb
import pytest
from pydantic import ValidationError

from evaluation.questions import (
    Figure,
    Question,
    load,
    overview,
    printed_forms,
    result_of,
    shown,
)
from evaluation.search import questions as asked
from ingest.manifest import load as manifest

DATABASE = Path(__file__).parents[2] / "data" / "analyst.duckdb"
RAW = Path(__file__).parents[2] / "data" / "raw"
TABLE = Path(__file__).parents[2] / "evaluation" / "analyst_questions.md"
NEEDED = {
    "number": 5,
    "comparison or ratio": 5,
    "reasons": 4,
    "numbers and reasons": 3,
    "probably not in the reports": 3,
}
QUESTIONS = load()
by_number = pytest.mark.parametrize("question", QUESTIONS, ids=lambda q: f"q{q.number}")


@pytest.fixture(scope="module")
def database() -> duckdb.DuckDBPyConnection:
    return duckdb.connect(str(DATABASE), read_only=True)


def page_text(database: duckdb.DuckDBPyConnection, report: str, page: int) -> str:
    """What the search knows about a page, on one line."""
    query = "select text from chunks where report_id = ? and page_pdf = ?"
    return " ".join(" ".join(text for (text,) in database.execute(query, [report, page]).fetchall())
                    .split())  # fmt: skip


def chosen_by_the_rule() -> dict[int, str]:
    """The first questions of each kind, in their order, until the numbers of EV-4 are reached."""
    rows = re.findall(r"^\| (\d+) \| .+? \| ([^|]+?) \|", TABLE.read_text(), re.MULTILINE)
    chosen: dict[int, str] = {}
    for number, kind in rows:
        kind = kind.split(": ")[-1]  # "number / reasons: reasons" names the main kind last
        if list(chosen.values()).count(kind) < NEEDED[kind]:
            chosen[int(number)] = kind
    return chosen


@pytest.mark.req("EV-4")
def test_twenty_questions_of_five_kinds() -> None:
    assert len(QUESTIONS) == 20
    assert {q.number: q.kind for q in QUESTIONS} == chosen_by_the_rule()


@pytest.mark.req("EV-4")
def test_at_least_three_questions_have_no_answer_in_the_reports() -> None:
    assert len([q for q in QUESTIONS if q.in_reports == "no"]) >= 3


@by_number
@pytest.mark.req("EV-5")
def test_question_is_taken_word_for_word(question: Question) -> None:
    assert question.question == asked()[question.number]


@by_number
@pytest.mark.req("EV-5")
def test_statement_figures_are_in_the_database(
    question: Question, database: duckdb.DuckDBPyConnection
) -> None:
    query = """select value_printed, status from facts
               where report_id = ? and page_pdf = ? and label = ? and year = ?"""
    for figure in question.figures:
        if figure.source != "statement":
            continue
        for report, page in figure.where():
            found = database.execute(query, [report, page, figure.line, figure.year]).fetchall()
            assert [value for value, _ in found] == [figure.value], (
                f"{figure.id} on {report} {page}"
            )
            assert found[0][1] in ("validated", "restated"), f"{figure.id} on {report} p. {page}"


@by_number
@pytest.mark.req("EV-5")
def test_quoted_figures_are_on_their_pages(
    question: Question, database: duckdb.DuckDBPyConnection
) -> None:
    for figure in question.figures:
        if figure.source != "text":
            continue
        for report, page in figure.where():
            text = page_text(database, report, page)
            assert any(shown(form, text) for form in printed_forms(figure)), (
                f"{figure.id} {figure.value} on {report} p. {page}"
            )


@by_number
@pytest.mark.req("EV-5")
def test_statement_figures_are_also_printed_where_the_file_says_so(
    question: Question, database: duckdb.DuckDBPyConnection
) -> None:
    for figure in question.figures:
        for report, page in figure.where(figure.also_on):
            text = page_text(database, report, page)
            assert any(shown(form, text) for form in printed_forms(figure)), (
                f"{figure.id} {figure.value} on {report} p. {page}"
            )


@by_number
@pytest.mark.req("EV-5")
def test_alternatives_fit_together(question: Question) -> None:
    ids = [figure.id for figure in question.figures]
    assert len(ids) == len(set(ids))
    groups = [figure.any_of for figure in question.figures if figure.any_of]
    assert all(groups.count(group) > 1 for group in groups), "a choice needs two figures"
    needed = {figure.id for figure in question.figures if figure.needed}
    for figure in question.figures:
        assert set(figure.counts_for) <= needed, figure.id
        assert not (figure.needed and figure.counts_for), figure.id


@by_number
@pytest.mark.req("EV-5")
def test_calculated_figures_follow_from_the_others(question: Question) -> None:
    for figure in question.figures:
        if figure.source == "calculated":
            exact = result_of(figure, question.figures)
            number = Decimal(figure.value.rstrip("%").replace(",", ""))
            assert round(exact, -int(number.as_tuple().exponent)) == number, figure.id


@by_number
@pytest.mark.req("EV-5")
def test_quotes_are_word_for_word(question: Question, database: duckdb.DuckDBPyConnection) -> None:
    for quote in question.evidence:
        text = page_text(database, quote.report, quote.page)
        if quote.outside_search:
            assert not text, f"{quote.report} p. {quote.page} can be searched after all"
        else:
            assert quote.says in text, f"{quote.says!r} on {quote.report} p. {quote.page}"


@by_number
@pytest.mark.req("EV-5")
def test_every_answer_has_a_source(question: Question) -> None:
    """Also an answer that says "not in the reports" needs something that was looked at."""
    assert question.evidence or question.figures
    if question.in_reports == "no":
        assert question.evidence
        assert not any(figure.needed for figure in question.figures)
    else:
        assert any(figure.needed for figure in question.figures)


@by_number
@pytest.mark.req("EV-4")
def test_expected_steps_can_be_carried_out(
    question: Question, database: duckdb.DuckDBPyConnection
) -> None:
    items = {row[0] for row in database.execute("select distinct item from facts").fetchall()}
    reports = {(report.company, report.fiscal_year) for report in manifest().reports}
    for step in (step for plan in question.plans for step in plan):
        kind, company, *rest = step.split()
        years = {int(word) for word in rest if word.isdigit()}
        if kind == "fact":
            assert rest[0] in items, step
        if kind == "narrative":
            assert {(company, year) for year in years} <= reports, step


@pytest.mark.req("EV-4")
def test_mistakes_in_the_file_are_found() -> None:
    good = QUESTIONS[0].model_dump(by_alias=True)
    Question.model_validate(good)
    changes: tuple[dict[str, object], ...] = (
        {"kind": "number and more"},
        {"plans": [["ratio MOL invented_ratio 2025"]]},
        {"plans": []},
        {"rubric": {2: "all", 0: "nothing"}},
        {"unknown": "field"},
    )
    for change in changes:
        with pytest.raises(ValidationError):
            Question.model_validate(good | change)


@pytest.mark.req("EV-5")
def test_part_of_a_longer_number_does_not_count() -> None:
    assert shown("7.6", "margin 7.6 USD/bbl")
    assert shown("7.6", "It was 7.6.")
    assert not shown("7.6", "revenue of 317.6 bn")
    assert not shown("506", "net debt 506,066")


@pytest.mark.req("EV-5")
def test_formula_knows_only_arithmetic_and_the_figures() -> None:
    def figure(**fields: object) -> Figure:
        return Figure.model_validate({"what": "x", "unit": "HUF million"} | fields)

    debt = figure(id="debt", value="(1,200)", source="text", places={"mol-2025": 254})
    half = figure(id="half", value="-600", source="calculated", formula="debt / 2")
    assert result_of(half, [debt, half]) == Decimal(-600)
    bad = figure(id="bad", value="1", source="calculated", formula="__import__('os')")
    with pytest.raises(ValueError):
        result_of(bad, [debt, bad])


@pytest.mark.req("EV-5")
def test_overview_names_figures_pages_and_missing_answers() -> None:
    rows = {row.split(" | ")[0]: row for row in overview(QUESTIONS)}
    assert len(rows) == 22
    assert "506,066 HUF million, mol-2025 p. 254" in rows["| 1"]
    assert "the reports do not say it" in rows["| 24"]


@by_number
@pytest.mark.req("EV-5")
def test_figures_and_quotes_are_in_the_pdf(question: Question) -> None:
    """The same once more without our own parsing, also for pages the app does not read."""
    pdfium = pytest.importorskip("pypdfium2")
    files = {report.id: RAW / report.pdf.file for report in manifest().reports}
    if not all(file.exists() for file in files.values()):
        pytest.skip("the reports are not downloaded")

    def text_of(report: str, page: int) -> str:
        text: str = pdfium.PdfDocument(files[report])[page - 1].get_textpage().get_text_range()
        return text

    def letters(text: str) -> str:
        return re.sub(r"[\W_]", "", text)  # spaces and hyphens differ between the two readings

    for quote in question.evidence:
        assert letters(quote.says) in letters(text_of(quote.report, quote.page)), quote.says
    for figure in question.figures:
        for report, page in (*figure.where(), *figure.where(figure.also_on)):
            text = text_of(report, page)
            assert any(shown(form, text) for form in printed_forms(figure)), (
                f"{figure.id} {figure.value} on {report} p. {page}"
            )
