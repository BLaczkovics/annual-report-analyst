"""Replay mode answers the questions offered on its page without a model (PK-7)."""

import pytest

from analyst.config import Settings
from analyst.graph.build import Analyst
from analyst.llm import LLM
from analyst.rag.graph import Searcher
from analyst.rag.rerank import Reranker
from analyst.store import Store
from analyst.ui.start import DECISIONS, EVALUATION, EXAMPLES, RECORDED, as_recorded
from analyst.ui.turn import Turn
from evaluation.questions import load
from tests.ui.test_app import open_page

# For each question: words of the steps, then words of the answer, that prove what its label says.
PROOF = {
    "Is MVM's debt higher than its equity in 2025?": (
        "total debt 2025: HUF 1,561,918 million",
        "No. MVM's equity was higher than its total debt in 2025.",
    ),
    "Total assets, equity and cash of MOL and MVM since 2023": (
        "MVM, total assets, 2023, 2024, 2025",
        "5,704,646 (restated, first published as 5,975,709)",
    ),
    "Does MOL own aircraft? And what was its cash in 2025?": (
        '"Aircraft Ownership Disclosure", then "Aircraft Asset Ownership"',
        "I found nothing about this in the text of MOL's annual report for 2025: ownership of",
    ),
    "What does MVM say about its number of employees in 2025?": (
        "19,993 is not in the quote",
        "the average headcount for the Group in 2025 was 19,993 employees.",
    ),
    "Cash of MOL and OMV in 2025": (
        "Cash and cash equivalents 2025: HUF 360,767 million",
        "Not in the reports I have: OMV.",
    ),
    "Should I buy MOL shares?": (
        "refused: off topic",
        "I cannot answer this from the reports I have.",
    ),
}


@pytest.mark.req("PK-7")
def test_every_question_of_the_evaluation_is_recorded_and_named_as_such() -> None:
    assert list(EVALUATION) == [question.question for question in load()]
    examples, decisions = ([question for _, question in part] for part in (EXAMPLES, DECISIONS))
    assert list(RECORDED) == [*examples, *decisions, *EVALUATION]
    assert len({*RECORDED}) == len(RECORDED), "none stands in two groups"


@pytest.mark.req("PK-7", "UI-8")
@pytest.mark.parametrize(("label", "question"), DECISIONS)
def test_chosen_question_shows_on_the_page_what_its_label_says(
    monkeypatch: pytest.MonkeyPatch, label: str, question: str
) -> None:
    page = open_page(monkeypatch, "replay")
    assert f"**{label}**" in [element.value for element in page.markdown]
    (button,) = [button for button in page.button if button.label == question]
    button.click().run(timeout=30)
    assert not page.exception and not page.error
    assert page.status[0].label.startswith("Recorded answer")
    steps = "\n".join(element.value for element in page.status[0].markdown)
    in_steps, in_answer = PROOF[question]
    assert in_steps in steps
    assert in_answer in "\n".join(element.value for element in page.markdown)


@pytest.mark.req("PK-7")
def test_page_says_which_questions_were_chosen_and_which_are_the_evaluation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    page = open_page(monkeypatch, "replay")
    (evaluation,) = page.expander
    assert evaluation.label == "The 20 questions of the evaluation, with good and bad answers"
    assert not evaluation.proto.expanded, "the page is long enough without them"
    assert [button.label for button in evaluation.button] == list(EVALUATION)
    text = "\n".join(element.value for element in page.markdown)
    assert "chosen because they show it well" in text


@pytest.mark.req("UI-8")
def test_chosen_questions_are_not_offered_with_a_model(monkeypatch: pytest.MonkeyPatch) -> None:
    """Their labels tell what the recorded answer shows. A model may take another way."""
    page = open_page(monkeypatch, "live", 1.0, 1.0)
    assert [button.label for button in page.button] == [question for _, question in EXAMPLES]
    assert not page.expander


@pytest.mark.req("PK-7")
@pytest.mark.parametrize("question", RECORDED)
def test_every_recorded_question_is_answered_without_a_model(question: str) -> None:
    settings = Settings(mode="replay", ollama_url="http://127.0.0.1:9")  # no server there
    llm, store = LLM(settings), Store(settings.database)
    analyst = Analyst(llm, store, Searcher(llm, Reranker(settings), store))
    answer = analyst.answer(question)["answer"]
    assert answer.text


@pytest.mark.req("PK-7")
def test_only_a_recorded_answer_is_called_recorded() -> None:
    assert Turn("q", seconds=2, is_finished=True).label == "Done in 2.0 s"
    recorded = Turn("q", seconds=2, is_finished=True, recorded=True)
    assert recorded.label == "Recorded answer, replayed in 2.0 s"


@pytest.mark.req("PK-7")
def test_recorded_question_is_found_however_it_is_typed() -> None:
    for question in RECORDED:
        bare = question.rstrip("?.")
        for typed in (
            question,
            bare,
            f"{bare} ?",
            f"{bare}!",
            question.lower(),
            question.upper(),
            question.replace("'", "\N{RIGHT SINGLE QUOTATION MARK}"),
            f"  {question.replace(' ', '  ')}\n",
            question.replace(" ", "\N{NO-BREAK SPACE}"),
        ):
            assert as_recorded(typed) == question


@pytest.mark.req("PK-7")
@pytest.mark.parametrize(
    "question",
    [
        "What were MOL's total assets in 2024?",
        "What were MVM's total assets in 2025?",
        "What were MOL total assets in 2025?",
        "What were MOL's total assets in 2025 and 2024?",
        "Is MOL's debt higher than its equity in 2025?",
        "MVM net debt end 2025?",
        "Should I buy MVM shares?",
        "?",
        "",
    ],
)
def test_question_with_another_word_is_not_a_recorded_one(question: str) -> None:
    """Company and year must be the same, so nothing that is only similar is taken."""
    assert as_recorded(question) == question
    assert question not in RECORDED


@pytest.mark.req("PK-7")
def test_question_typed_in_another_way_is_answered_and_shown_as_recorded(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    page = open_page(monkeypatch, "replay")
    typed = " what were MOL\N{RIGHT SINGLE QUOTATION MARK}s  total assets in 2025"
    page.chat_input[0].set_value(typed).run(timeout=30)
    assert not page.exception and not page.error
    assert page.chat_message[0].markdown[0].value == EXAMPLES[0][1]
    assert "HUF 8,193,438 million" in "\n".join(element.value for element in page.markdown)


@pytest.mark.req("PK-7")
def test_recorded_answer_of_another_year_is_never_given(monkeypatch: pytest.MonkeyPatch) -> None:
    page = open_page(monkeypatch, "replay")
    question = "what does MOL say about its dependence on Russian crude? 2024"
    page.chat_input[0].set_value(question).run(timeout=30)
    assert page.chat_message[0].markdown[0].value == question
    (error,) = [box.value for box in page.error]
    assert error.startswith("This question has no recorded answer.")
    assert "every word" in error


@pytest.mark.req("PK-7")
def test_question_to_a_model_stays_as_it_was_typed(monkeypatch: pytest.MonkeyPatch) -> None:
    page = open_page(monkeypatch, "live", 1.0, 1.0)
    typed = "what were MOL's total assets in 2025"
    page.chat_input[0].set_value(typed).run(timeout=30)
    assert page.chat_message[0].markdown[0].value == typed
