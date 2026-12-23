"""What stands on the page before the first question, beside an answer, and after the next one."""

from collections.abc import Iterator
from typing import Any

import pytest
import streamlit as st
from streamlit.elements.lib.mutable_status_container import StatusContainer
from streamlit.testing.v1 import AppTest

from analyst.config import Settings
from analyst.graph.build import Analyst
from analyst.llm import LLM, Unavailable
from analyst.store import Store
from analyst.tools import explain_change
from analyst.ui.show import lines
from analyst.ui.start import EXAMPLES, RECORDED
from tests.ui.test_app import open_page

DATA = Settings().database

ASSETS = "What were MOL's total assets in 2025?"
NET_DEBT = "MVM net debt 2025"
REASON = "How did MVM's revenue change in 2025, and what does management give as the reason?"
SHEETS = "See the spreadsheet here"
ALL = "Download all figures as a spreadsheet"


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
    assert [button.label for button in page.button] == list(RECORDED), "replay: the recorded ones"
    assert len({kind for kind, _ in EXAMPLES}) == len(EXAMPLES) == 5
    assert "cannot" in text


@pytest.mark.req("UI-8")
def test_example_is_asked_with_a_click_and_the_first_page_goes(page: AppTest) -> None:
    page.button[0].click().run(timeout=30)
    assert not page.exception
    assert page.chat_message[0].markdown[0].value == EXAMPLES[0][1]
    assert "HUF 8,193,438 million" in words(page)
    assert "cannot" not in words(page)
    assert EXAMPLES[0][0] not in words(page), "no kinds of questions beside an answer"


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
    assert steps.label.startswith("Recorded answer, replayed in ")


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
    assert panel.label == 'Passages for "reason for revenue change", MVM: kept 4 of 12'
    text = "\n".join(element.value for element in panel.markdown)
    assert "**Searched for:** reason for revenue change" in text
    assert text.count("**kept**") == 4
    assert text.count("**dropped**") == 8
    assert text.count("similarity 0.") == text.count("reranker ") == 12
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
    assert images(source) == 2


@pytest.mark.req("UI-6")
def test_answer_with_figures_can_be_downloaded(page: AppTest) -> None:
    ask(page, "test")
    assert downloads(page) == [ALL]
    ask(page, ASSETS)
    assert downloads(page) == ["Download as a spreadsheet", ALL]


@pytest.mark.req("UI-6", "PK-7")
def test_all_figures_can_be_downloaded_at_any_time(
    page: AppTest, monkeypatch: pytest.MonkeyPatch
) -> None:
    """In replay mode too. The file is made only for those who click: it takes a few seconds."""
    built: list[Store] = []
    monkeypatch.setattr("analyst.ui.comparison.comparison", built.append)
    page.run(timeout=30)
    assert downloads(page) == [ALL], "before the first question"
    ask(page, ASSETS)
    ask(page, NET_DEBT)
    assert downloads(page).count(ALL) == 1, "the same button after every answer"
    assert not built


def downloads(page: AppTest) -> list[str]:
    return [button.proto.label for button in page.get("download_button")]


@pytest.mark.req("UI-6")
def test_spreadsheet_can_be_seen_without_downloading_it(page: AppTest) -> None:
    ask(page, "test")
    assert not [box for box in page.expander if box.label == SHEETS]
    ask(page, NET_DEBT)
    (box,) = [box for box in page.expander if box.label == SHEETS]
    assert [tab.label for tab in box.tabs] == ["Figures", "Calculations"]
    figures, results = (tab.dataframe[0].value for tab in box.tabs)
    assert [*figures["Value"]] == ["1,254,617", "307,301", "271,030"]
    assert [*results["Result of"]] == ["net debt"]
    assert [*results["Result"]] == ["1,290,888"]


@pytest.mark.req("UI-2")
def test_error_stays_with_its_question(page: AppTest) -> None:
    ask(page, "Something never recorded?")
    ask(page, ASSETS)
    assert page.error[0].value.startswith("This question has no recorded answer.")
    assert page.status[0].label == "Stopped"
    assert "HUF 8,193,438 million" in words(page)


@pytest.mark.req("UI-1", "UI-5")
def test_years_of_one_line_share_a_box(page: AppTest) -> None:
    ask(page, "Total assets, equity and cash of MOL and MVM since 2023")
    assert "| MOL | total assets, HUF million | 7,703,125 | 8,474,001 | 8,193,438 |" in words(page)
    assert [box.label for box in page.expander[:-1]] == [
        SHEETS,
        "Total assets, MOL: 2023, 2024, 2025",
        "Total equity, MOL: 2023, 2024, 2025",
        "Cash and cash equivalents, MOL: 2023, 2024, 2025",
        "Total assets, MVM: 2023, 2024, 2025",
        "Equity, MVM: 2023, 2024, 2025",
        "Cash and cash equivalents, MVM: 2023, 2024, 2025",
    ]
    assert images(page.expander[1]) == 2, "2024 and 2025 stand on one page"


def draw_boxes(company: str, name: str, years: list[int]) -> None:
    """A page with nothing but the sources of some figures. Runs as a script of its own."""
    from pathlib import Path
    from typing import Any, cast

    from analyst.ratios import RATIOS
    from analyst.store import Store
    from analyst.tools import compute_ratio, explain_change
    from analyst.ui.show import show_figures

    data = Path("data")
    store, line = Store(data / "analyst.duckdb"), cast(Any, name)
    ratios = compute_ratio(store, company, line, years).calculations if name in RATIOS else []
    figures = ratios if len(years) == 1 else explain_change(store, company, line, years).changes
    show_figures(figures, data / "pages")


def boxes(company: str, name: str, years: list[int]) -> AppTest:
    page = AppTest.from_function(draw_boxes, args=(company, name, years)).run(timeout=20)
    assert not page.exception
    return page


def images(box: Any) -> int:
    return [type(child).__name__ for child in box.children.values()].count("Image")


@pytest.mark.req("UI-1")
@pytest.mark.parametrize("company", ["MOL", "MVM"])
def test_box_of_several_changes_does_not_say_that_all_went_one_way(company: str) -> None:
    page = boxes(company, "total_assets", [2023, 2024, 2025])  # up and down, or down and up
    (box,) = page.expander
    assert box.label.startswith(f"Change in Total assets, {company}: 2023 to 2024")
    text = words(page)
    assert "**Increase in Total assets, 20" in text
    assert "**Decrease in Total assets, 20" in text


@pytest.mark.req("UI-1")
def test_box_shows_each_printed_figure_once() -> None:
    text = words(boxes("MOL", "total_assets", [2023, 2024, 2025]))
    assert text.count("**Total assets, 2023: ") == 1
    assert text.count("**Total assets, 2024: ") == 2, "one from each report"
    assert text.count("**Total assets, 2025: ") == 1


@pytest.mark.req("UI-1", "UI-5", "UI-7")
def test_lines_behind_a_change_have_their_page_and_picture() -> None:
    page = boxes("MVM", "operating_cash_flow", [2024, 2025])  # its lines begin on page 11
    assert "Changes in inventories" in words(page)
    assert "[11](https://bet.hu/" in words(page)
    assert images(page.expander[0]) == 2


@pytest.mark.req("UI-4", "UI-7")
def test_ratio_on_the_figures_first_published_has_its_inputs() -> None:
    page = boxes("MVM", "current_ratio", [2024])
    text = words(page)
    assert "**2024 on the figures first published: 1.15**" in text
    assert "HUF 2,408,321 million" in text
    assert "HUF 2,137,258 million" in text
    assert "MVM annual report 2024, PDF page 8" in text
    assert images(page.expander[0]) == 4, "two pages of two reports"


@pytest.mark.req("UI-4")
def test_ratio_that_was_first_published_otherwise_says_for_which_year_and_from_where() -> None:
    text = words(boxes("MVM", "current_ratio", [2023, 2024, 2025]))
    assert (
        "**2024 on the figures first published: 1.15** (MVM annual report 2024, PDF pages 8 and 9)"
    ) in text


def test_bar_in_a_label_does_not_shift_the_table() -> None:
    (change,) = explain_change(Store(DATA), "MOL", "total_assets", [2024, 2025]).changes
    part = change.parts[0]
    label = part.new.model_copy(update={"label": "Trade|other"})
    parts = (part.model_copy(update={"new": label}),)
    row = lines(change.model_copy(update={"parts": parts})).splitlines()[-1]
    assert row.startswith(r"| Trade\|other | ")


@pytest.mark.req("UI-3")
def test_passages_nobody_judged_are_not_called_dropped(
    page: AppTest, monkeypatch: pytest.MonkeyPatch
) -> None:
    complete = LLM.complete

    def fails(self: LLM, messages: Any, schema: Any, *rest: Any, **options: Any) -> Any:
        if schema.__name__ == "Verdicts":
            raise Unavailable("the model does not answer")
        return complete(self, messages, schema, *rest, **options)

    monkeypatch.setattr(LLM, "complete", fails)
    ask(page, REASON)
    (panel,) = [box for box in page.expander if box.label.startswith("Passages")]
    text = "\n".join(element.value for element in panel.markdown)
    assert "stopped" in panel.label
    assert "the model does not answer" in text
    assert "dropped" not in text
    assert text.count("**not judged**") == 12


@pytest.mark.req("UI-1")
def test_signs_in_a_question_do_not_change_how_it_looks(page: AppTest) -> None:
    ask(page, "What is *organic* capex of $1bn and $2bn_x_?")
    assert page.chat_message[0].markdown[0].value == (
        r"What is \*organic\* capex of \$1bn and \$2bn\_x\_?"
    )


def stop_after(monkeypatch: pytest.MonkeyPatch, events: int, error: Exception | None) -> None:
    """End the run in the middle of an answer, as another question or an error does."""
    watch = Analyst.watch

    def cut(self: Analyst, question: str) -> Iterator[Any]:
        for number, event in enumerate(watch(self, question)):
            if number == events:
                if error:
                    raise error
                st.stop()
            yield event

    monkeypatch.setattr(Analyst, "watch", cut)


@pytest.mark.req("UI-1", "UI-2")
def test_steps_appear_while_the_answer_is_written_and_nothing_old_twice(
    page: AppTest, monkeypatch: pytest.MonkeyPatch
) -> None:
    ask(page, ASSETS)
    with monkeypatch.context() as patch:
        stop_after(patch, 3, None)  # plan began and ended, facts began
        ask(page, NET_DEBT)
    old, new = page.status
    assert old.label.startswith("Recorded answer")
    assert new.label == "Working: facts"
    assert [line.value.split("**")[1] for line in new.markdown] == ["plan"]
    assert [box.label for box in page.expander] == [
        SHEETS,
        "Total assets, MOL, 2025: HUF 8,193,438 million",
    ]
    questions = [m.markdown[0].value for m in page.chat_message if m.name == "user"]
    assert questions == [ASSETS, NET_DEBT]


@pytest.mark.req("UI-2")
def test_list_of_steps_stays_open_while_the_answer_is_written(
    page: AppTest, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Streamlit closes the list with every update that does not say that it is open."""
    updates: list[dict[str, object]] = []
    update = StatusContainer.update

    def watched(self: StatusContainer, **given: object) -> None:
        updates.append(given)
        update(self, **given)  # type: ignore[arg-type]

    monkeypatch.setattr(StatusContainer, "update", watched)
    ask(page, "What were MOL's total assets in 2025?")
    working = [given for given in updates if str(given.get("label", "")).startswith("Working")]
    assert len(working) > 2
    assert all(given.get("expanded") is True for given in working)


@pytest.mark.req("UI-2")
def test_question_that_was_cut_short_stays_with_its_steps(
    page: AppTest, monkeypatch: pytest.MonkeyPatch
) -> None:
    with monkeypatch.context() as patch:
        stop_after(patch, 3, None)
        ask(page, NET_DEBT)
    ask(page, ASSETS)
    first, second = page.status
    assert first.label == "Stopped before the answer was ready"
    assert "net debt" in first.markdown[0].value
    assert second.label.startswith("Recorded answer")


@pytest.mark.req("UI-2")
def test_unexpected_error_stays_with_its_question(
    page: AppTest, monkeypatch: pytest.MonkeyPatch
) -> None:
    with monkeypatch.context() as patch:
        stop_after(patch, 3, RuntimeError("database gone"))
        ask(page, NET_DEBT)
    ask(page, ASSETS)
    assert "database gone" in page.error[0].value
    assert page.status[0].label == "Stopped"
    assert "HUF 8,193,438 million" in words(page)
