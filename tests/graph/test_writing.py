"""From the results to the answer: what the model may add, and what it may not."""

from collections.abc import Mapping, Sequence
from pathlib import Path

import pytest

from analyst.graph.build import Analyst
from analyst.graph.nodes import REMOVED
from analyst.llm import LLM, Call, InvalidAnswer, Reply, Unavailable
from analyst.rag.graph import Searcher
from analyst.store import Store
from analyst.types import Passage, SearchResult
from analyst.ui.describe import describe
from tests.graph.scripted import Scripted, written

STORE = Store(Path(__file__).parents[2] / "data" / "analyst.duckdb")
CASH = {"asks": "cash", "kind": "figure", "company": "MOL", "name": "cash", "years": [2025]}
STATIONS = {
    "asks": "stations", "kind": "narrative", "company": "MOL", "topic": "stations", "years": [2025],
}  # fmt: skip
FUEL = STATIONS | {"asks": "MOL's cash", "topic": "sales of fuel", "company": "MVM"}
QUESTION = "MOL's cash and stations in 2025"
TEXT = "At the end of the year MOL ran 2,311 service stations. Sales of fuel rose by 4%."


class Found(Searcher):
    """Finds what it is given, without a search."""

    def __init__(self, *texts: str) -> None:
        self.passages = [
            Passage(
                id=f"p{page}", company="MOL", report="MOL annual report 2025", year=2025,
                kind="commentary", section="Retail", text=text, page_pdf=page, page_printed=page,
                score=0.5, grade="answers",
            )
            for page, text in enumerate(texts, 27)
        ]  # fmt: skip

    def search(
        self, question: str, topic: str, company: str, years: Sequence[int]
    ) -> tuple[SearchResult, tuple[Call, ...]]:
        result = SearchResult(
            company=company, years=tuple(years), topic=topic, queries=[], passages=self.passages
        )
        return result, ()


def reading(*findings: tuple[str, str], stated: str = "yes") -> Mapping[str, object]:
    return {
        "stated": stated,
        "not_stated": "",
        "findings": [
            {"passage": "passage_1", "quote": quote, "sentence": sentence}
            for quote, sentence in findings
        ],
    }


RIGHT = ("MOL ran 2,311 service stations.", "MOL ran 2,311 service stations.")
WRONG = ("Sales of fuel rose by 4%.", "MOL's sales of fuel rose by 5%.")
INVENTED = ("MOL is number one.", "MOL is number one.")


def run(llm: LLM, texts: Sequence[str] = (TEXT,)) -> tuple[list[str], str]:
    nodes = list(Analyst(llm, STORE, Found(*texts)).stream(QUESTION))
    return [name for name, _ in nodes], nodes[-1][1]["answer"].text


@pytest.mark.req("GR-4", "UI-1")
def test_figure_and_passage_are_given_each_with_its_page() -> None:
    names, text = run(Scripted(written(CASH, STATIONS), readings=[reading(RIGHT)]))
    assert names == ["plan", "facts", "research", "synthesise", "verify"]
    assert "MOL's cash in 2025 was HUF 360,767 million (Cash and cash equivalents 2025," in text
    assert "- MOL ran 2,311 service stations. (MOL annual report 2025, PDF page 27)" in text
    assert "Passages that may help" not in text


@pytest.mark.req("GR-5")
def test_wrong_sentence_is_written_again_with_the_reason_and_the_right_one_stays() -> None:
    corrected = (WRONG[0], "MOL's sales of fuel rose by 4%.")
    llm = Scripted(
        written(CASH, STATIONS), readings=[reading(RIGHT, WRONG), reading(corrected, INVENTED)]
    )
    names, text = run(llm)
    assert names[-4:] == ["synthesise", "verify", "synthesise", "verify"]
    assert "- MOL's sales of fuel rose by 5%. (5 is not in the quote)" in llm.prompts[-1]
    assert len(llm.prompts) == 3, "the choice about the figures is not made again"
    assert "- MOL ran 2,311 service stations." in text
    assert "- MOL's sales of fuel rose by 4%." in text
    assert "number one" not in text


@pytest.mark.req("GR-5")
def test_after_two_wrong_sentences_the_report_speaks_for_itself() -> None:
    llm = Scripted(written(CASH, STATIONS), readings=[reading(WRONG), reading(WRONG)])
    names, text = run(llm)
    assert names.count("synthesise") == 2
    assert '- "Sales of fuel rose by 4%." (MOL annual report 2025, PDF page 27)' in text
    assert "5%" not in text
    assert REMOVED not in text


@pytest.mark.req("GR-5")
def test_invented_quote_is_left_out_and_the_user_is_told() -> None:
    llm = Scripted(written(CASH, STATIONS), readings=[reading(INVENTED), reading(INVENTED)])
    _, text = run(llm)
    assert "number one" not in text
    assert REMOVED in text
    assert "MOL annual report 2025, PDF page 27" in text, "the page is still worth reading"


@pytest.mark.req("GR-5")
@pytest.mark.parametrize("second", [reading(RIGHT), reading(RIGHT, INVENTED)])
def test_second_draft_does_not_lose_a_true_quote(second: Mapping[str, object]) -> None:
    llm = Scripted(written(CASH, STATIONS), readings=[reading(RIGHT, WRONG), second])
    _, text = run(llm)
    assert '- "Sales of fuel rose by 4%." (MOL annual report 2025, PDF page 27)' in text
    assert "number one" not in text


@pytest.mark.req("GR-5")
def test_second_draft_cannot_deny_what_the_first_one_quoted() -> None:
    llm = Scripted(
        written(CASH, STATIONS), readings=[reading(WRONG), reading(INVENTED, stated="no")]
    )
    assert '- "Sales of fuel rose by 4%."' in run(llm)[1]


@pytest.mark.req("GR-5")
def test_user_is_told_if_the_second_draft_leaves_an_invented_quote_out() -> None:
    llm = Scripted(written(CASH, STATIONS), readings=[reading(RIGHT, INVENTED), reading(RIGHT)])
    assert REMOVED in run(llm)[1]


def test_same_words_are_given_once_and_the_correction_is_kept() -> None:
    """The second draft quoted one sentence more. Its repetition pushed the correction out."""
    longer = (f"{RIGHT[0]} {WRONG[0]}", "MOL ran 2,311 service stations in 2025.")
    corrected = (WRONG[0], "MOL's sales of fuel rose by 4%.")
    llm = Scripted(
        written(CASH, STATIONS), readings=[reading(RIGHT, WRONG), reading(longer, corrected)]
    )
    _, text = run(llm)
    assert text.count("2,311") == 1
    assert "- MOL's sales of fuel rose by 4%." in text


def test_reason_from_the_same_sentence_is_kept() -> None:
    quote = "Sales of fuel rose by 4%, mainly due to tourism."
    both = reading(
        (quote, "MOL's sales of fuel rose by 4%."), (quote, "The main reason for it was tourism.")
    )
    _, text = run(Scripted(written(CASH, STATIONS), readings=[both]), texts=(quote,))
    assert "The main reason for it was tourism." in text


def test_wrong_sentence_does_not_push_out_the_right_one() -> None:
    right = (WRONG[0], "MOL's sales of fuel rose by 4%.")
    boast = (WRONG[0], "MOL's sales of fuel rose by 4%, indicating strength.")
    llm = Scripted(written(CASH, STATIONS), readings=[reading(boast, right)])
    names, text = run(llm)
    assert names.count("synthesise") == 1
    assert "- MOL's sales of fuel rose by 4%. (MOL" in text


def test_nothing_is_called_left_out_if_a_right_sentence_took_its_place() -> None:
    right = (WRONG[0], "MOL's sales of fuel rose by 4%.")
    llm = Scripted(written(CASH, STATIONS), readings=[reading(WRONG, RIGHT), reading(right)])
    _, text = run(llm)
    assert REMOVED not in text
    assert "- MOL's sales of fuel rose by 4%. (MOL" in text


def test_true_quote_comes_before_additions_of_the_second_draft() -> None:
    text = f"{TEXT} MOL opened 12 shops. MOL closed one refinery."
    more = [
        ("MOL opened 12 shops.", "MOL opened 12 shops."),
        ("MOL closed one refinery.", "MOL closed one refinery."),
    ]
    llm = Scripted(written(CASH, STATIONS), readings=[reading(RIGHT, WRONG), reading(*more)])
    _, answer = run(llm, texts=(text,))
    assert '- "Sales of fuel rose by 4%."' in answer
    assert "- MOL opened 12 shops." in answer


def test_right_sentence_is_not_cut_off_without_a_word() -> None:
    quotes = ("Volumes grew by 4% to 210.", "Rijeka runs again.", "Storage was sold.")
    first = reading(
        (quotes[0], "Volumes reached 210."),
        (quotes[0], "Volumes grew by 7%."),
        (quotes[1], quotes[1]),
    )
    llm = Scripted(written(CASH, STATIONS), readings=[first, reading((quotes[2], quotes[2]))])
    _, text = run(llm, texts=(" ".join(quotes),))
    assert "- Storage was sold." in text


def test_second_draft_can_say_that_it_is_only_a_part() -> None:
    right = (WRONG[0], "MOL's sales of fuel rose by 4%.")
    llm = Scripted(
        written(CASH, STATIONS), readings=[reading(WRONG), reading(right, stated="partly")]
    )
    assert "These passages answer only a part of this" in run(llm)[1]


@pytest.mark.req("GR-4", "GR-5")
def test_every_search_is_checked() -> None:
    plan = written(STATIONS, FUEL)
    text = run(Scripted(plan, readings=[reading(WRONG), reading(RIGHT), reading(WRONG)]))[1]
    assert "5%" not in text
    invented = [reading(INVENTED), reading(RIGHT), reading(INVENTED)]
    assert REMOVED in run(Scripted(plan, readings=invented))[1]


@pytest.mark.req("GR-4")
def test_half_a_sentence_does_not_turn_the_meaning() -> None:
    bad = ("expect to pay a penalty", "MOL expects to pay a penalty.")
    llm = Scripted(written(CASH, STATIONS), readings=[reading(bad)] * 2)
    _, text = run(llm, texts=("MOL does not expect to pay a penalty.",))
    assert "- MOL expects to pay" not in text


def test_two_statements_from_one_row_are_both_given() -> None:
    row = "Hungary 11.5 10.0 15"
    both = reading((row, "MOL produced 11.5 in Hungary."), (row, "In 2024, Hungary produced 10.0."))
    _, text = run(Scripted(written(CASH, STATIONS), readings=[both]), texts=(row,))
    assert "11.5 in Hungary" in text
    assert "Hungary produced 10.0" in text


def test_quote_from_another_passage_that_was_found_counts() -> None:
    llm = Scripted(written(CASH, STATIONS), readings=[reading(RIGHT)])
    _, text = run(llm, texts=("Something else.", TEXT))
    assert "- MOL ran 2,311 service stations. (MOL annual report 2025, PDF page 28)" in text


@pytest.mark.req("GR-7")
def test_search_that_could_not_be_written_about_is_tried_again() -> None:
    class Interrupted(Scripted):
        interrupted = False

        def complete(self, prompt: str, schema: type | None = None) -> Reply:  # type: ignore[type-arg]
            if schema is not None and schema.__name__ == "Reading" and not self.interrupted:
                self.interrupted = True
                raise Unavailable("no server")
            return super().complete(prompt, schema)

    llm = Interrupted(
        written(STATIONS, FUEL), readings=[reading(WRONG), reading(RIGHT), reading(WRONG)]
    )
    assert "2,311 service stations." in run(llm)[1]


@pytest.mark.req("GR-6")
def test_name_that_a_passage_mentions_is_not_called_missing() -> None:
    """ "Not in the reports I have: Lukoil" stood below three sentences about Lukoil."""
    plan = written(CASH, STATIONS).model_copy(update={"other_companies": ["OMV", "Lukoil"]})
    source = "MOL buys crude from Lukoil. MOL ran 2,311 service stations."
    nodes = Analyst(Scripted(plan, readings=[reading(RIGHT)]), STORE, Found(source)).answer(
        "MOL's cash and stations in 2025, and what about OMV and Lukoil?"
    )
    assert "Not in the reports I have: OMV." in nodes["answer"].text


@pytest.mark.req("GR-6")
def test_figure_that_the_reports_do_not_have_is_named_although_a_passage_has_the_word() -> None:
    """A page that speaks of 2019, of a quarter or of OMV does not give the figure asked for."""
    plan = written(CASH, STATIONS).model_copy(update={"other_companies": ["OMV"]})
    source = "In 2019 and in the last quarter, OMV sold stations. MOL ran 2,311 service stations."
    state = Analyst(Scripted(plan, readings=[reading(RIGHT)]), STORE, Found(source)).answer(
        "MOL's cash in 2019, in the last quarter and in 2025, OMV's cash, and MOL's stations?"
    )
    assert "Not in the reports I have: OMV; quarter; 2019." in state["answer"].text


@pytest.mark.req("GR-6")
@pytest.mark.parametrize(
    "question",
    [
        "Why did MOL's revenue fall in June 2025?",
        "How did the fire of June 2025 affect MOL's revenue?",
    ],
)
def test_month_that_may_be_the_time_of_an_event_is_said_not_to_be_the_period(question: str) -> None:
    revenue = CASH | {"asks": "revenue", "name": "revenue"}
    analyst = Analyst(Scripted(written(revenue)), STORE, Found())
    text = analyst.answer(question)["answer"].text
    assert "HUF 8,696,283 million" in text
    assert "The figures are for full years and their last day, not for June 2025." in text
    for whole in ("MOL's revenue", "Explain MOL's revenue from 1 January 2025 to the end of"):
        assert "for full years" not in analyst.answer(f"{whole} 2025")["answer"].text


@pytest.mark.req("GR-6")
def test_figures_left_out_because_of_a_part_of_a_year_are_named_beside_a_search() -> None:
    revenue = CASH | {"asks": "revenue", "name": "revenue", "years": [2024]}
    analyst = Analyst(
        Scripted(written(revenue, CASH, STATIONS), readings=[reading(RIGHT)]), STORE, Found(TEXT)
    )
    question = "MOL's revenue in 2024, its cash at 30 June 2025, and how many stations it ran?"
    text = analyst.answer(question)["answer"].text
    assert "Not in the reports I have: 30 June 2025. The statements have full years" in text
    assert "So I looked up no figure for this question." in text


@pytest.mark.req("GR-6")
def test_part_of_another_word_does_not_answer_for_a_company() -> None:
    plan = written(CASH, STATIONS).model_copy(update={"other_companies": ["Eni"]})
    source = "Seniors get a discount. MOL ran 2,311 service stations."
    state = Analyst(Scripted(plan, readings=[reading(RIGHT)]), STORE, Found(source)).answer(
        "Cash and stations of MOL and Eni in 2025?"
    )
    assert "Not in the reports I have: Eni." in state["answer"].text


def test_step_line_claims_no_check_that_was_not_made() -> None:
    llm = Scripted(written(CASH, STATIONS), readings=[reading(INVENTED, stated="no")])
    *_, (node, state) = Analyst(llm, STORE, Found(TEXT)).stream(QUESTION)
    assert describe(node, state) == "nothing to check"


@pytest.mark.req("RAG-4", "GR-6")
def test_passage_that_only_comes_close_is_shown_in_its_own_words() -> None:
    """In 6 of 20 evaluation questions the page number was all that was left of a useful quote."""
    said = (RIGHT[0], "MOL ran 9,999 service stations.")  # the sentence of the model is not shown
    _, text = run(Scripted(written(STATIONS), readings=[reading(said, INVENTED, stated="no")]))
    assert text == (
        "I found no passage in MOL's reports that answers what you ask about this: stations."
        " The closest passages say:\n\n"
        '- "At the end of the year MOL ran 2,311 service stations."'
        " (MOL annual report 2025, PDF page 27)"
    )


@pytest.mark.req("RAG-4", "GR-5")
def test_close_passage_without_a_true_quote_is_only_named() -> None:
    _, text = run(Scripted(written(STATIONS), readings=[reading(INVENTED, stated="no")]))
    assert text.endswith("The closest: MOL annual report 2025, PDF page 27.")
    assert "number one" not in text
    assert REMOVED not in text


@pytest.mark.req("GR-6")
def test_nothing_is_claimed_about_what_was_not_found() -> None:
    """ "MOL owns aircraft" stood above "I found nothing about this"."""
    llm = Scripted(written(CASH, STATIONS))
    _, text = run(llm, texts=())
    assert len(llm.prompts) == 1, "without a passage, there is nothing to write about"
    assert "leave it out: stations" in llm.prompts[0]
    assert "I found nothing about this in the text of MOL's annual report for 2025" in text


@pytest.mark.req("UI-1", "GR-6")
def test_signs_in_a_topic_do_not_change_how_the_answer_looks() -> None:
    topic = STATIONS | {"topic": "*organic* capex of $1bn or $2bn"}
    _, text = run(Scripted(written(CASH, topic)), texts=())
    assert r"for 2025: \*organic\* capex of \$1bn or \$2bn." in text


@pytest.mark.req("GR-7")
@pytest.mark.parametrize("error", [Unavailable("no server"), InvalidAnswer("cut off", ())])
def test_figures_and_pages_are_given_although_the_model_cannot_write(error: Exception) -> None:
    class Broken(Scripted):
        def complete(self, prompt: str, schema: type | None = None) -> Reply:  # type: ignore[type-arg]
            if schema is not None and schema.__name__ == "Draft":
                return super().complete(prompt, schema)
            raise error

    *_, (_, before), (_, state) = Analyst(
        Broken(written(CASH, STATIONS)), STORE, Found(TEXT)
    ).stream(QUESTION)
    assert "HUF 360,767 million" in state["answer"].text
    assert "Passages that may help, searched for stations: MOL annual" in state["answer"].text
    assert str(error) in describe("synthesise", before)


@pytest.mark.req("UI-1", "GR-6")
@pytest.mark.parametrize(
    ("question", "starts", "never"),
    [
        (
            "Is MVM's debt higher than its equity in 2025?",
            "No. MVM's equity was higher than its total debt in 2025.",
            "Yes",
        ),
        (
            "Which of the two had the higher operating margin in 2025?",
            "MVM's operating margin was higher than MOL's in 2025.",
            "Yes",
        ),
        (
            "why did mol's operating cash flow fall",
            "That is not so: MOL's operating cash flow rose from 2024 to 2025.",
            "fell by",
        ),
        (
            "MOL ffo / net debt 2025",
            "I have no figure for exactly this: ffo / net debt.",
            "ffo / net debt in 2025 was",
        ),
        (
            "average equity of MVM for 2024 and 2025",
            "MVM's average equity was HUF 2,106,712 million, the average of the figures for",
            "I have no figure",
        ),
        (
            "Does MOL own aircraft? And what was its cash in 2025?",
            "MOL's cash in 2025 was HUF 360,767 million",
            "MOL owns",
        ),
        (
            "What did the rating agencies object to in their last review of MVM?",
            "I found no passage in MVM's reports that answers what you ask about this:",
            "From the text",
        ),
    ],
)
def test_faults_of_the_first_version(model: LLM, question: str, starts: str, never: str) -> None:
    """Found on 18 to 20 December: false sentences around the right figures."""
    text = Analyst(model, STORE).answer(question)["answer"].text
    assert text.startswith(starts)
    assert never not in text


@pytest.mark.req("GR-5")
def test_quote_is_not_lost_because_a_part_of_it_was_used_for_something_else() -> None:
    both = f"{RIGHT[0]} {WRONG[0]}"
    text = f"{RIGHT[0]} {WRONG[0]}"
    first, second = reading((both, "MOL's sales of fuel rose by 5%.")), reading(RIGHT)
    _, answer = run(Scripted(written(CASH, STATIONS), readings=[first, second]), texts=(text,))
    assert "Sales of fuel rose by 4%." in answer


@pytest.mark.req("GR-5")
@pytest.mark.parametrize(
    ("first", "second"),
    [
        (reading(RIGHT, INVENTED), reading((WRONG[0], "MOL's sales of fuel rose by 4%."))),
        (reading(RIGHT, ("", "MOL has 9 refineries.")), reading(RIGHT)),
        (reading(INVENTED), reading(INVENTED, stated="no")),
    ],
)
def test_user_is_told_whatever_else_the_second_draft_says(
    first: Mapping[str, object], second: Mapping[str, object]
) -> None:
    _, answer = run(Scripted(written(CASH, STATIONS), readings=[first, second]))
    assert "number one" not in answer
    assert "refineries" not in answer
    assert REMOVED in answer


@pytest.mark.req("GR-5")
def test_user_is_told_why_there_are_quotation_marks() -> None:
    llm = Scripted(written(CASH, STATIONS), readings=[reading(WRONG), reading(WRONG)])
    _, answer = run(llm)
    assert '- "Sales of fuel rose by 4%."' in answer
    assert "In quotation marks: the words of the report" in answer
    _, answer = run(Scripted(written(CASH, STATIONS), readings=[reading(RIGHT)]))
    assert "In quotation marks" not in answer


@pytest.mark.req("GR-5")
def test_same_sentence_can_be_right_with_one_quote_and_wrong_with_another() -> None:
    text = "Sales rose by 4%. Margins were stable."
    both = reading(
        ("Sales rose by 4%.", "Sales rose by 4%."), ("Margins were stable.", "Sales rose by 4%.")
    )
    _, answer = run(Scripted(written(CASH, STATIONS), readings=[both, both]), texts=(text,))
    assert "- Sales rose by 4%. (MOL" in answer
    assert '- "Margins were stable."' in answer


@pytest.mark.req("GR-5")
def test_new_quote_of_the_second_draft_is_not_lost_either() -> None:
    text = f"{TEXT} MOL opened 12 shops."
    right = (WRONG[0], "MOL's sales of fuel rose by 4%.")
    drafts = [
        reading(RIGHT, WRONG),
        reading(right, ("MOL opened 12 shops.", "It opened 13 shops.")),
    ]
    _, answer = run(Scripted(written(CASH, STATIONS), readings=drafts), texts=(text,))
    assert '- "MOL opened 12 shops."' in answer


@pytest.mark.req("GR-5")
def test_another_sentence_about_the_same_place_is_no_correction() -> None:
    text = "The refinery in Rijeka runs again."
    sold = "MOL sold the refinery in Rijeka."
    drafts = [reading((sold, sold)), reading((text, text))]
    _, answer = run(Scripted(written(CASH, STATIONS), readings=drafts), texts=(text,))
    assert REMOVED in answer
