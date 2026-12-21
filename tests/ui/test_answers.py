"""What stands on the page before the first question, beside an answer, and after the next one."""

import pytest
from streamlit.testing.v1 import AppTest

from analyst.config import Settings
from analyst.graph.build import Analyst
from analyst.llm import LLM
from analyst.store import Store
from analyst.ui.start import EXAMPLES
from tests.ui.test_app import open_page

ASSETS = "What were MOL's total assets in 2025?"
NET_DEBT = "MVM net debt 2025"
REASON = "How did MVM's revenue change in 2025, and what does management give as the reason?"


def ask(page: AppTest, question: str) -> AppTest:
    page.chat_input[0].set_value(question).run(timeout=30)
    assert not page.exception
    return page


def words(page: AppTest) -> str:
    return "\n".join(element.value for element in page.markdown)


@pytest.fixture
def page(monkeypatch: pytest.MonkeyPatch) -> AppTest:
    return open_page(monkeypatch, "replay")


@pytest.mark.req("UI-8")
def test_first_page_says_what_can_be_asked(page: AppTest) -> None:
    text = words(page)
    assert "| MOL | 2023, 2024, 2025 | 2024, 2025 |" in text
    assert "| MVM | 2023, 2024, 2025 | 2024, 2025 |" in text
    assert [button.label for button in page.button] == [question for _, question in EXAMPLES]
    assert len({kind for kind, _ in EXAMPLES}) == len(EXAMPLES) == 5
    assert "cannot" in text


@pytest.mark.req("UI-8")
def test_example_is_asked_with_a_click_and_the_first_page_goes(page: AppTest) -> None:
    page.button[0].click().run(timeout=30)
    assert not page.exception
    assert page.chat_message[0].markdown[0].value == EXAMPLES[0][1]
    assert "HUF 8,193,438 million" in words(page)
    assert not page.button
    assert "cannot" not in words(page)


@pytest.mark.req("UI-8", "PK-7")
@pytest.mark.parametrize(("kind", "question"), EXAMPLES)
def test_every_example_has_an_answer(kind: str, question: str) -> None:
    settings = Settings(mode="replay")
    answer = Analyst(LLM(settings), Store(settings.database)).answer(question)["answer"]
    assert not answer.refused
    assert answer.figures or answer.findings


@pytest.mark.req("UI-2")
def test_steps_of_the_search_are_shown_with_their_times(page: AppTest) -> None:
    (steps,) = ask(page, REASON).status
    lines = [element.value for element in steps.markdown]
    names = [line.split("**")[1] for line in lines]
    start = names.index("rewrite")
    assert names[start : start + 5] == ["rewrite", "retrieve", "rerank", "grade", "research"]
    assert all(" s)" in line for line in lines)
    assert lines[start].startswith("- "), "a step inside another one"
    assert 'MVM, search for "reason for revenue change", 2025' in lines[start + 4]
    assert "MVM, change of revenue, 2024, 2025" in "\n".join(lines)
    assert steps.label.startswith("Done in ")


@pytest.mark.req("UI-2")
def test_steps_stay_with_their_answer_after_the_next_question(page: AppTest) -> None:
    ask(page, ASSETS)
    ask(page, NET_DEBT)
    first, second = page.status
    assert "total assets" in first.markdown[0].value
    assert "net debt" in second.markdown[0].value
    questions = [m.markdown[0].value for m in page.chat_message if m.name == "user"]
    assert questions == [ASSETS, NET_DEBT]


@pytest.mark.req("UI-1")
def test_old_answer_is_shown_once(page: AppTest) -> None:
    """After an answer the page is built once more from what is kept.

    So the next question finds every old element in its place, and the browser shows none twice.
    """
    ask(page, ASSETS)
    before = [(type(element).__name__, getattr(element, "label", "")) for element in page.main]
    page.run(timeout=30)
    after = [(type(element).__name__, getattr(element, "label", "")) for element in page.main]
    assert before == after
    ask(page, NET_DEBT)
    labels = [box.label for box in page.expander]
    assert sum(label.startswith("Total assets, MOL, 2025") for label in labels) == 1


@pytest.mark.req("UI-3")
def test_passages_are_shown_with_scores_and_what_became_of_them(page: AppTest) -> None:
    ask(page, REASON)
    (panel,) = [box for box in page.expander if box.label.startswith("Passages")]
    assert panel.label == 'Passages for "reason for revenue change", MVM: kept 4 of 8'
    text = "\n".join(element.value for element in panel.markdown)
    assert "**Searched for:** reason for revenue change" in text
    assert text.count("**kept**") == 4
    assert text.count("**dropped**") == 4
    assert text.count("similarity 0.") == text.count("reranker ") == 8
    assert "annual%20report.pdf#page=216" in text


@pytest.mark.req("UI-4", "UI-7")
def test_ratio_shows_formula_inputs_and_links_to_their_pages(page: AppTest) -> None:
    ask(page, NET_DEBT)
    (source,) = [box for box in page.expander if box.label.startswith("net debt")]
    text = "\n".join(element.value for element in source.markdown)
    assert "**Formula:** long term debt + short term debt - cash" in text
    link = "https://bet.hu/newkibdata/129451475/MVM%20Group%202025%20annual%20report.pdf#page="
    assert text.count(link + "9)") == 2
    assert text.count(link + "8)") == 1


@pytest.mark.req("UI-5")
def test_source_shows_a_picture_of_each_page_once(page: AppTest) -> None:
    ask(page, NET_DEBT)  # debt is on page 9, cash on page 8
    (source,) = [box for box in page.expander if box.label.startswith("net debt")]
    assert [type(child).__name__ for child in source.children.values()].count("Image") == 2


@pytest.mark.req("UI-6")
def test_answer_with_figures_can_be_downloaded(page: AppTest) -> None:
    ask(page, "test")
    assert not page.get("download_button")
    ask(page, ASSETS)
    assert len(page.get("download_button")) == 1


@pytest.mark.req("UI-2")
def test_error_stays_with_its_question(page: AppTest) -> None:
    ask(page, "Something never recorded?")
    ask(page, ASSETS)
    assert "never recorded" in page.error[0].value
    assert page.status[0].label == "Stopped"
    assert "HUF 8,193,438 million" in words(page)


@pytest.mark.req("UI-1", "UI-5")
def test_years_of_one_line_share_a_box(page: AppTest) -> None:
    ask(page, "Total assets, equity and cash of MOL and MVM since 2023")
    assert "| MOL | total assets, HUF million | 7,703,125 | 8,474,001 | 8,193,438 |" in words(page)
    assert [box.label for box in page.expander] == [
        "Total assets, MOL: 2023, 2024, 2025",
        "Total equity, MOL: 2023, 2024, 2025",
        "Cash and cash equivalents, MOL: 2023, 2024, 2025",
        "Total assets, MVM: 2023, 2024, 2025",
        "Equity, MVM: 2023, 2024, 2025",
        "Cash and cash equivalents, MVM: 2023, 2024, 2025",
    ]
    kinds = [type(child).__name__ for child in page.expander[0].children.values()]
    assert kinds.count("Image") == 2, "2024 and 2025 stand on one page"
