"""How the parts of an answer are put together."""

from pathlib import Path

import pytest

from analyst.compose import about_figures, about_text, below, plain
from analyst.store import Store
from analyst.tools import compute_ratio, explain_change
from analyst.types import Choice, Figure, Finding, Item, Passage, Reading, SearchResult

STORE = Store(Path(__file__).parents[2] / "data" / "analyst.duckdb")


def fact(company: str, item: Item, year: int = 2025) -> Figure:
    found = STORE.fact(company, item, year)
    assert found is not None
    return found


def figures_text(question: str, figures: list[Figure], choice: Choice | None = None) -> str:
    return "\n\n".join(about_figures(question, figures, [], choice))


@pytest.mark.req("UI-1", "GR-4")
def test_one_figure_is_one_sentence_with_unit_and_page() -> None:
    assert figures_text("MOL total assets 2025", [fact("MOL", "total_assets")]) == (
        "MOL's total assets in 2025 were HUF 8,193,438 million"
        " (Total assets 2025, MOL annual report 2025, PDF page 199)."
    )


@pytest.mark.req("UI-1")
def test_yes_or_no_comes_first() -> None:
    said = "MOL's equity was higher than its total liabilities in 2025."
    figures = [fact("MOL", "equity"), fact("MOL", "total_liabilities")]
    choice = Choice(statements=[said], reply="yes")
    question = "Is MOL's equity higher than its liabilities?"
    text = figures_text(question, figures, choice)
    assert text.startswith(f"Yes. {said}\n\n- MOL's equity in 2025 was HUF")


@pytest.mark.parametrize(
    "question", ["Which has more cash, MOL or MVM?", "Does MOL or MVM have more cash?"]
)
def test_yes_is_no_answer_to_which(question: str) -> None:
    said = "MOL's cash was higher than MVM's in 2025."
    figures = [fact("MOL", "cash"), fact("MVM", "cash")]
    text = figures_text(question, figures, Choice(statements=[said], reply="yes"))
    assert text.startswith(said)


def test_statement_that_code_did_not_make_is_not_shown() -> None:
    choice = Choice(statements=["MOL is the best company."], reply="yes")
    assert "best" not in figures_text("Is MOL's cash high?", [fact("MOL", "cash")], choice)


@pytest.mark.req("UI-1")
@pytest.mark.parametrize(
    ("question", "item", "said"),
    [
        ("why did mol's operating cash flow fall", "operating_cash_flow", "rose"),
        ("Why did MOL's equity grow in 2025?", "equity", "fell"),
    ],
)
def test_wrong_premise_is_corrected(question: str, item: Item, said: str) -> None:
    change = explain_change(STORE, "MOL", item, [2024, 2025]).changes[0]
    text = figures_text(question, [change], Choice(other=["equity"]))
    assert text.startswith(f"That is not so: MOL's {item.replace('_', ' ')} {said} from 2024")
    assert "no figure" not in text


@pytest.mark.parametrize(
    "question",
    [
        "Why did MOL's equity fall in 2025?",
        "Did MOL's equity grow in 2025?",
        "Did it fall or grow?",
        "MOL's equity in 2025",
    ],
)
def test_right_or_open_question_is_not_corrected(question: str) -> None:
    change = explain_change(STORE, "MOL", "equity", [2024, 2025]).changes[0]
    assert "not so" not in figures_text(question, [change])


@pytest.mark.req("GR-6")
@pytest.mark.parametrize(
    ("question", "named"),
    [
        ("MOL ffo / net debt 2025", "ffo / net debt"),
        ("What is MOL's net debt/equity in 2025?", "net debt/equity"),
    ],
)
def test_one_side_of_a_ratio_is_not_the_ratio(question: str, named: str) -> None:
    """It wrote that FFO to net debt was HUF 674,824 million."""
    net_debt = compute_ratio(STORE, "MOL", "net_debt", [2025]).calculations[0]
    text = figures_text(question, [net_debt], Choice(quantity="x"))
    assert text.startswith(f"I have no figure for exactly this: {named}. The closest I have:")
    assert "MOL's net debt in 2025 was HUF 674,824 million" in text


@pytest.mark.req("GR-6")
def test_cover_on_ebitda_is_not_called_the_one_on_ebit() -> None:
    cover = compute_ratio(STORE, "MOL", "ebitda_to_interest_paid", [2025]).calculations[0]
    choice = Choice(quantity="interest cover on EBIT")
    text = figures_text("interest cover on EBIT for MOL in 2025", [cover], choice)
    assert text.startswith("I have no figure for exactly this: interest cover on EBIT.")
    assert "no figure" not in figures_text("interest cover of MOL in 2025", [cover], choice)


@pytest.mark.req("GR-6")
@pytest.mark.parametrize(
    "question", ["average equity of MVM for 2024 and 2025", "MVM's equity, average of two years"]
)
def test_average_is_named_as_missing(question: str) -> None:
    figures = [fact("MVM", "equity", 2024), fact("MVM", "equity")]
    assert "I do not work out averages." in figures_text(question, figures)
    assert "average" not in figures_text("MVM equity, and average headcount", figures)


@pytest.mark.req("GR-6")
def test_figure_that_is_something_else_is_said_to_be_the_closest() -> None:
    choice = Choice(quantity="impairments", other=["total assets"])
    text = figures_text("MOL impairments 2025", [fact("MOL", "total_assets")], choice)
    assert text.startswith("I have no figure for exactly this: impairments. The closest I have:")


def test_words_that_are_not_in_the_question_are_not_quoted_as_the_question() -> None:
    choice = Choice(quantity="EBITDA before HUF 5 million", other=["total assets"])
    text = figures_text("MOL impairments 2025", [fact("MOL", "total_assets")], choice)
    assert text.startswith("I have no figure for exactly what you ask.")


def test_figures_beside_the_question_come_last() -> None:
    choice = Choice(other=["cash", "equity"])
    figures = [fact("MOL", "equity"), fact("MOL", "cash")]
    text = figures_text("MOL's cash in 2025", figures, choice)
    assert text.index("MOL's cash") < text.index("Also looked up") < text.index("MOL's equity")


@pytest.mark.req("UI-1")
def test_one_remark_for_each_company_not_for_each_line() -> None:
    """Five remarks followed one comparison and hid the answer."""
    figures: list[Figure] = [
        compute_ratio(STORE, company, "net_debt_to_ebitda", [2025]).calculations[0]
        for company in ("MOL", "MVM")
    ]
    (text,) = below(figures)
    assert text.count("How MOL draws these lines:") == 1
    assert text.count("How MVM draws these lines:") == 1
    assert "long term debt and short term debt (includes lease liabilities)" in text
    assert len(text.splitlines()) == 3, "the formula once, and one line for each company"


PASSAGE = Passage(
    id="p1", company="MOL", report="MOL annual report 2025", year=2025, kind="notes", section="",
    text="MOL runs *2,311* stations for $5.", page_pdf=27, page_printed=27, score=0.5,
    grade="answers",
)  # fmt: skip
SEARCH = SearchResult(
    company="MOL", years=(2025,), topic="stations", queries=[], passages=[PASSAGE]
)
FINDING = Finding(passage=PASSAGE, quote=PASSAGE.text, sentence="MOL runs 2,311 stations.")


@pytest.mark.req("UI-1", "UI-9")
def test_text_is_given_with_its_page_and_marked_as_not_checked() -> None:
    reading = Reading(stated="yes", not_stated="", findings=[FINDING])
    (text,) = about_text(SEARCH, reading)
    assert "no sum checks the numbers" in text
    assert text.endswith("- MOL runs 2,311 stations. (MOL annual report 2025, PDF page 27)")


@pytest.mark.req("RAG-4", "GR-6")
def test_passage_that_only_comes_close_is_not_called_an_answer() -> None:
    reading = Reading(stated="no", not_stated="", findings=[FINDING])
    assert list(about_text(SEARCH, reading)) == [
        "I found no passage in MOL's reports that states this: stations."
        " The closest: MOL annual report 2025, PDF page 27."
    ]


def test_part_of_an_answer_is_called_a_part() -> None:
    reading = Reading(stated="partly", not_stated="the countries.", findings=[FINDING])
    *_, last = about_text(SEARCH, reading)
    assert last == (
        "These passages answer only a part of this: stations. Probably missing: the countries."
    )


def test_signs_in_a_report_do_not_change_the_page() -> None:
    assert plain("a *b* $5 and $6\n# c") == "a \\*b\\* \\$5 and \\$6 \\# c"
