"""One question through the whole graph, with recorded answers of the real model."""

import shutil
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path

import duckdb
import pytest

from analyst.config import Settings
from analyst.graph.build import MAX_NODES, Analyst
from analyst.graph.nodes import REMOVED
from analyst.graph.state import State
from analyst.llm import LLM, Call, InvalidAnswer, Reply
from analyst.plans import MAX_STEPS, Draft, FactStep, WrittenFigure
from analyst.rag.graph import Searcher
from analyst.rag.rerank import Reranker
from analyst.ratios import RATIOS
from analyst.store import Store
from analyst.types import Fact, SearchResult

DATABASE = Path(__file__).parents[2] / "data" / "analyst.duckdb"


def nodes_run(analyst: Analyst, question: str) -> tuple[list[str], State]:
    steps = list(analyst.stream(question))
    return [name for name, _ in steps], steps[-1][1]


@pytest.fixture
def analyst(model: LLM) -> Analyst:
    return Analyst(model, Store(DATABASE))


@pytest.mark.req("GR-3")
def test_total_assets_with_unit_and_page(analyst: Analyst) -> None:
    names, state = nodes_run(analyst, "What were MOL's total assets in 2025?")
    assert names == ["plan", "facts", "synthesise", "verify"]
    answer = state["answer"]
    assert (
        "HUF 8,193,438 million (Total assets 2025, MOL annual report 2025, PDF page 199)"
        in answer.text
    )
    assert answer.text.startswith("MOL"), "a sentence, not only the figure"
    assert [fact.label for fact in answer.figures] == ["Total assets"]
    assert isinstance(fact := answer.figures[0], Fact)
    assert fact.status == "validated"


@pytest.mark.req("GR-3")
def test_state_keeps_plan_results_draft_and_times(analyst: Analyst) -> None:
    state = analyst.answer("What were MOL's total assets in 2025?")
    assert state["plan"].steps == [FactStep(company="MOL", item="total_assets", years=[2025])]
    assert list(state["results"]) == ["s1"]
    assert "[f1]" in state["draft"]
    assert (state["problems"], state["attempts"]) == ({}, 1)
    timings = {timing.node: timing for timing in state["timings"]}
    assert timings["plan"].model_seconds > 0
    assert timings["facts"].model_seconds == 0


def test_two_lines_are_two_steps(analyst: Analyst) -> None:
    names, state = nodes_run(analyst, "How much equity and how much cash did MOL have in 2025?")
    assert names == ["plan", "facts", "facts", "synthesise", "verify"]
    assert "HUF 4,562,393 million" in state["answer"].text
    assert "HUF 360,767 million" in state["answer"].text


@pytest.mark.req("GR-2")
def test_question_outside_the_reports_is_refused(analyst: Analyst) -> None:
    names, state = nodes_run(analyst, "Should I buy MOL shares?")
    assert names == ["plan"]
    assert state["answer"].refused
    text = state["answer"].text
    assert text.startswith("I cannot answer this")
    assert "annual reports of MOL and MVM" in text
    assert "HUF" not in text


@pytest.mark.req("GR-3")
def test_second_company_is_answered_too(analyst: Analyst) -> None:
    answer = analyst.answer("How much cash did MVM have at the end of 2025?")["answer"]
    (fact,) = answer.figures
    assert isinstance(fact, Fact)
    assert (fact.company, fact.item, fact.year, fact.status) == ("MVM", "cash", 2025, "validated")
    assert (
        f"{fact.amount} (Cash and cash equivalents 2025, MVM annual report 2025, PDF page 8)"
        in answer.text
    )


@pytest.mark.req("ING-5")
def test_figure_that_was_changed_later_comes_from_the_later_report(analyst: Analyst) -> None:
    answer = analyst.answer("What were MVM's total assets in 2024?")["answer"]
    assert (
        "HUF 5,704,646 million (Total assets 2024, MVM annual report 2025, PDF page 8; restated"
        in answer.text
    )
    assert isinstance(fact := answer.figures[0], Fact)
    assert fact.status == "restated"


@pytest.mark.req("GR-6")
def test_missing_figure_is_named(model: LLM, tmp_path: Path) -> None:
    path = Path(shutil.copy(DATABASE, tmp_path / "without.duckdb"))
    with duckdb.connect(str(path)) as db:
        db.execute("DELETE FROM facts WHERE item = 'cash' AND report_id LIKE 'mvm%'")
    state = Analyst(model, Store(path)).answer("How much cash did MVM have at the end of 2025?")
    assert state["answer"].text == "Not in the reports I have: MVM, cash, 2025."
    assert state["answer"].figures == []


@pytest.mark.req("ING-11")
def test_added_company_and_year_can_be_asked_about_without_new_code(tmp_path: Path) -> None:
    path = Path(shutil.copy(DATABASE, tmp_path / "more.duckdb"))
    with duckdb.connect(str(path)) as db:
        db.execute("INSERT INTO reports VALUES ('abc-2026', 'ABC', 2026, 'ABC report', '', '', '')")
        db.execute("""
            INSERT INTO facts SELECT * REPLACE ('new' AS id, 'abc-2026' AS report_id, 2026 AS year)
            FROM facts WHERE id = 'mol-2025/balance_sheet/0/2025'
        """)

    class Later(Scripted):
        def complete(self, prompt: str, schema: type | None = None) -> Reply:  # type: ignore[type-arg]
            if schema is None:
                return super().complete(prompt)
            self.prompts.append(prompt)
            step = {
                "asks": "",
                "kind": "figure",
                "company": "ABC",
                "name": "property_plant_equipment",
            }
            steps = [step | {"years": [2026]}]
            plan = {
                "asked_for": [],
                "period": "2026",
                "other_companies": [],
                "verdict": "answer",
                "steps": steps,
            }
            return Reply(schema.model_validate(plan), ())  # type: ignore[attr-defined]

    llm = Later(["It was [f1]."])
    state = Analyst(llm, Store(path)).answer("What is ABC's property worth in 2026?")
    assert "(Property, plant and equipment 2026, ABC report, PDF page 199)" in state["answer"].text
    assert "reports of ABC, MOL and MVM." in llm.prompts[0]
    assert "for any of the years 2023, 2024, 2025 and 2026." in llm.prompts[0]


class Scripted(LLM):
    """Plans one lookup, then gives the drafts it was told to."""

    def __init__(self, drafts: Iterable[str]) -> None:
        super().__init__(Settings(ollama_url="http://127.0.0.1:9"))
        self.drafts = iter(drafts)
        self.prompts: list[str] = []

    def complete(self, prompt: str, schema: type | None = None) -> Reply:  # type: ignore[type-arg]
        self.prompts.append(prompt)
        call = Call("", "", 0, 0, 0, 0, 0, replayed=True)
        step = WrittenFigure(
            asks="", kind="figure", company="MOL", name="total_assets", years=[2025]
        )
        plan = Draft(period="2025", other_companies=[], steps=[step])
        return Reply(plan if schema else next(self.drafts), (call,))


def test_rejected_draft_is_written_again_once() -> None:
    llm = Scripted(["They were 8,193,438.", "They were [f1]."])
    names, state = nodes_run(Analyst(llm, Store(DATABASE)), "MOL total assets?")
    assert names == ["plan", "facts", "synthesise", "verify", "synthesise", "verify"]
    assert "'8,193,438.' is typed as a number" in llm.prompts[-1]
    assert state["answer"].text.startswith(
        "They were HUF 8,193,438 million (Total assets 2025, MOL"
    )
    assert REMOVED not in state["answer"].text


def test_sentence_rejected_twice_is_removed_and_the_user_is_told() -> None:
    llm = Scripted(["They were 8.", "They were [f1]. That is 5 percent more."])
    names, state = nodes_run(Analyst(llm, Store(DATABASE)), "MOL total assets?")
    assert names.count("synthesise") == 2
    text = state["answer"].text
    assert "percent" not in text
    assert text.endswith(REMOVED)


def written(*steps: Mapping[str, object]) -> Draft:
    return Draft.model_validate({"period": "2025", "other_companies": [], "steps": steps})


class Planner(Scripted):
    """Returns the draft it was given, or fails like a model that gave no valid plan twice."""

    def __init__(self, draft: Draft | None, text: str = "It was [f1].") -> None:
        super().__init__([text])
        self.draft = draft

    def complete(self, prompt: str, schema: type | None = None) -> Reply:  # type: ignore[type-arg]
        if schema is None:
            return super().complete(prompt)
        call = Call("", "", 0, 0, 1.5, 0, 0, replayed=True)
        if self.draft is None:
            raise InvalidAnswer("no valid Draft after two attempts", (call, call))
        return Reply(self.draft, (call,))


@pytest.mark.req("GR-2")
def test_without_a_valid_plan_the_question_is_refused_and_the_time_counted() -> None:
    names, state = nodes_run(Analyst(Planner(None), Store(DATABASE)), "Cash in 2025?")
    assert names == ["plan"]
    assert state["answer"].refused
    assert state["answer"].text.startswith("I could not split this question into steps.")
    assert state["timings"][0].model_seconds == 3


class NoSearch(Searcher):
    def search(
        self, question: str, topic: str, company: str, years: Sequence[int]
    ) -> tuple[SearchResult, tuple[Call, ...]]:
        years = tuple(years)
        found = SearchResult(company=company, years=years, topic=topic, queries=[], passages=[])
        return found, ()


@pytest.mark.req("GR-1", "GR-2", "GR-7")
def test_every_kind_of_step_runs_in_its_node() -> None:
    draft = written(
        {"asks": "why", "kind": "narrative", "company": "MVM", "topic": "why", "years": [2025]},
        {"asks": "", "kind": "figure", "company": "MOL", "name": "current_ratio", "years": [2025]},
        {"asks": "", "kind": "change", "company": "MVM", "name": "revenue", "years": [2025]},
    )
    planner, store = Planner(draft), Store(DATABASE)
    ranker = Reranker(planner.settings)
    names, state = nodes_run(
        Analyst(planner, store, NoSearch(planner, ranker, store)), "What, in 2025?"
    )
    looked_up = ["facts"] * 3  # two inputs of the ratio, and revenue
    calculated = ["calculate"] * 2
    assert names == ["plan", *looked_up, *calculated, "research", "synthesise", "verify"]
    assert list(state["results"]) == ["s1", "s2", "s3", "s4", "s5", "s6"]


@pytest.mark.req("GR-2")
def test_longest_plan_stays_within_the_limit_of_the_graph() -> None:
    names = [*RATIOS][: MAX_STEPS // 2]
    draft = written(
        *(
            {"asks": "", "kind": "figure", "company": company, "name": name, "years": [2025]}
            for company in ("MOL", "MVM")
            for name in names
        )
    )
    planner = Planner(draft)
    planner.drafts = iter(["It was 5.", "It was 5."])  # rejected twice
    nodes, _ = nodes_run(Analyst(planner, Store(DATABASE)), "All of MOL and MVM, in 2025")
    assert (nodes.count("calculate"), nodes.count("synthesise")) == (MAX_STEPS, 2)
    assert len(nodes) < MAX_NODES


def test_same_step_twice_runs_once() -> None:
    ratio = {"asks": "", "kind": "figure", "company": "MOL", "name": "net_debt", "years": [2025]}
    cash = ratio | {"name": "cash"}
    draft = written(ratio, cash, ratio)
    nodes, state = nodes_run(Analyst(Planner(draft), Store(DATABASE)), "MOL in 2025")
    assert (nodes.count("facts"), nodes.count("calculate")) == (3, 1)
    assert len(state["plan"].steps) == 2, "net debt, and the cash that was asked for"


@pytest.mark.req("GR-6")
def test_company_without_a_report_is_named_beside_the_answer() -> None:
    step = {"asks": "", "kind": "figure", "company": "MOL", "name": "cash", "years": [2025]}
    draft = written(step).model_copy(update={"other_companies": ["OMV"]})
    state = Analyst(Planner(draft), Store(DATABASE)).answer("Cash of MOL and OMV in 2025?")
    assert state["answer"].text.endswith("Not in the reports I have: OMV.")


@pytest.mark.req("TL-2", "GR-6", "GR-7")
def test_ratio_is_answered_by_the_tool_with_definition_and_pages() -> None:
    step = {"asks": "", "kind": "figure", "company": "MVM", "name": "net_debt", "years": [2025]}
    planner = Planner(written(step), "Net debt of MVM was [f1] in 2025.")
    state = Analyst(planner, Store(DATABASE)).answer("MVM net debt 2025")
    text = state["answer"].text
    assert text.startswith(
        "Net debt of MVM was HUF 1,290,888 million (net debt 2025, MVM annual report 2025, PDF"
        " pages 8 and 9)"
    )
    assert "Net debt = long term debt + short term debt - cash." in text
    # The model is told about the result only, not about its inputs or the value.
    assert "[f1] net debt, MVM, 2025\n" in planner.prompts[-1]
    assert "[f2]" not in planner.prompts[-1]
    assert "1,290,888" not in planner.prompts[-1]


@pytest.mark.req("TL-5", "GR-7")
def test_change_is_answered_with_the_lines_behind_it() -> None:
    step = {"asks": "", "kind": "change", "company": "MOL", "name": "operating_profit"}
    planner = Planner(written(step | {"years": [2024, 2025]}), "It fell by [f1].")
    state = Analyst(planner, Store(DATABASE)).answer("Which lines moved MOL's operating profit?")
    text = state["answer"].text
    assert (
        "It fell by HUF 148,384 million (25.4%) (Profit from operation, down from HUF 584," in text
    )
    assert "Raw materials and consumables used HUF +687,005 million" in text
    assert "[f1] Decrease in Profit from operation, MOL, 2024 to 2025" in planner.prompts[-1]


@pytest.mark.req("TL-4", "GR-6")
def test_ratio_that_cannot_be_calculated_leaves_its_inputs_and_the_reason(tmp_path: Path) -> None:
    path = Path(shutil.copy(DATABASE, tmp_path / "failed.duckdb"))
    with duckdb.connect(str(path)) as db:
        db.execute("UPDATE facts SET status = 'failed' WHERE item = 'cash' AND year = 2025")
    step = {"asks": "", "kind": "figure", "company": "MOL", "name": "net_debt", "years": [2025]}
    planner = Planner(written(step), "Net debt of MOL was [f1].")
    answer = Analyst(planner, Store(path)).answer("MOL net debt 2025")["answer"]
    text = answer.text
    assert planner.prompts == [], "the model would call an input by the name of the ratio"
    assert "Long-term debt, MOL, 2025: HUF 654,194 million (MOL annual report 2025, PDF" in text
    assert [figure.label for figure in answer.figures] == ["Long-term debt", "Short-term debt"]
    assert "Cash and cash equivalents of MOL for 2025 is not available" in text
    assert "MOL's net debt for 2025 cannot be calculated" in text
    assert "HUF 674,824" not in text


@pytest.mark.req("GR-6")
def test_figure_asked_for_is_not_hidden_by_a_ratio_that_uses_it() -> None:
    margin = {"asks": "", "kind": "figure", "company": "MOL", "name": "operating_margin"}
    revenue = margin | {"name": "revenue", "years": [2023, 2025]}
    planner = Planner(written(margin | {"years": [2025]}, revenue), "It was [f1].")
    state = Analyst(planner, Store(DATABASE)).answer("Revenue 2023 and 2025, margin 2025 of MOL")
    text = state["answer"].text
    assert "HUF 8,908,499 million" in text
    assert "HUF 8,696,283 million" in text
    assert "5.0%" in text
    assert "Profit from operation" not in planner.prompts[-1], "nobody asked for this input"


@pytest.mark.req("GR-6")
def test_figure_the_draft_leaves_out_is_added() -> None:
    cash = {"asks": "", "kind": "figure", "company": "MOL", "name": "cash", "years": [2025]}
    planner = Planner(written(cash, cash | {"company": "MVM"}), "Cash of MOL was [f1].")
    answer = Analyst(planner, Store(DATABASE)).answer("Cash of MOL and MVM in 2025")["answer"]
    assert "Cash and cash equivalents, MVM, 2025: HUF 271,030 million (MVM annual" in answer.text
    assert len(answer.figures) == 2


@pytest.mark.req("TL-5", "GR-6")
def test_lines_behind_a_change_are_shown_even_if_the_draft_names_the_total_only() -> None:
    step = {"asks": "", "kind": "change", "company": "MVM", "name": "net_profit"}
    planner = Planner(written(step | {"years": [2023, 2025]}), "It fell by [f3].")
    question = "MVM profit after tax from 2023 to 2025, what drove it"
    text = Analyst(planner, Store(DATABASE)).answer(question)["answer"].text
    assert text.count("Effect of single lines on Profit after tax of MVM") == 2


@pytest.mark.req("TL-1", "TL-5", "GR-6")
def test_figures_asked_for_beside_their_change_are_given_as_well() -> None:
    """With the change alone, the model wrote the change where the figure belonged."""
    figure = {"asks": "", "kind": "figure", "company": "MVM", "name": "total_assets"}
    years = {"years": [2024, 2025]}
    planner = Planner(written(figure | years, figure | years | {"kind": "change"}))
    question = "What were MVM's total assets in 2024 and 2025, and how did they change?"
    Analyst(planner, Store(DATABASE)).answer(question)
    assert "[f1] Total assets, MVM, 2024\n[f2] Total assets, MVM, 2025\n" in planner.prompts[-1]
    assert "[f3] Increase in Total assets, MVM, 2024 to 2025" in planner.prompts[-1]


@pytest.mark.req("TL-4", "GR-6")
def test_figure_of_a_change_that_failed_is_not_lost(tmp_path: Path) -> None:
    path = Path(shutil.copy(DATABASE, tmp_path / "failed.duckdb"))
    with duckdb.connect(str(path)) as db:
        db.execute(
            "UPDATE facts SET status = 'failed' WHERE id = 'mol-2025/income_statement/0/2024'"
        )
    step = {"asks": "", "kind": "change", "company": "MOL", "name": "revenue"}
    planner = Planner(written(step | {"years": [2023, 2025]}))
    text = Analyst(planner, Store(path)).answer("MOL revenue from 2023 to 2025")["answer"].text
    assert "HUF 8,696,283 million" in text


@pytest.mark.req("TL-2", "TL-5")
def test_change_of_a_ratio_is_worked_out_by_the_tool() -> None:
    step = {"asks": "", "kind": "change", "company": "MOL", "name": "net_debt"}
    planner = Planner(written(step | {"years": [2024, 2025]}), "It moved by [f1].")
    question = "did mol's net debt go up or down in 2025 and by how much"
    text = Analyst(planner, Store(DATABASE)).answer(question)["answer"].text
    assert text.startswith("It moved by HUF 144,570 million (17.6%) (net debt, down from HUF 819,")


@pytest.mark.req("GR-6")
def test_plan_that_is_as_long_as_it_can_be_says_that_something_may_be_missing() -> None:
    step = {"asks": "", "kind": "figure", "company": "MOL", "years": [2025]}
    full = [step | {"name": name} for name in [*RATIOS][:MAX_STEPS]]
    for steps, said in ((full, True), (full[:-1], False)):
        state = Analyst(Planner(written(*steps)), Store(DATABASE)).answer("All of MOL in 2025")
        assert ("may ask for more" in state["answer"].text) == said


@pytest.mark.req("GR-5")
def test_figure_of_another_company_is_rejected_with_the_reason() -> None:
    step = {"asks": "", "kind": "figure", "company": "MOL", "name": "revenue", "years": [2025]}
    planner = Planner(written(step, step | {"company": "MVM"}))
    planner.drafts = iter(
        ["MOL had [f2], while MVM had [f2].", "MOL had [f1], while MVM had [f2]."]
    )
    question = "Revenue of MOL and MVM in 2025"
    text = Analyst(planner, Store(DATABASE)).answer(question)["answer"].text
    assert "[f2] belongs to MVM, not to MOL" in planner.prompts[-1]
    assert text.startswith("MOL had HUF 8,696,283 million")


@pytest.mark.req("TL-4", "GR-6")
@pytest.mark.parametrize("ratio", [{"kind": "figure"}, {"kind": "change", "years": [2023, 2024]}])
def test_figure_without_a_year_before_is_given_also_if_a_ratio_uses_it(
    ratio: dict[str, object],
) -> None:
    change = {"asks": "", "kind": "change", "company": "MOL", "name": "revenue", "years": [2023]}
    margin = change | {"name": "net_margin"} | ratio
    planner = Planner(written(change, margin))
    question = "How did MOL's revenue change in 2023, and what was the net margin?"
    text = Analyst(planner, Store(DATABASE)).answer(question)["answer"].text
    assert "HUF 8,908,499 million" in text
    assert "from 2022 to 2023 cannot be calculated" in text


@pytest.mark.req("TL-4", "GR-6")
def test_input_of_a_year_without_a_ratio_is_not_offered_as_the_ratio(tmp_path: Path) -> None:
    """The model wrote "the equity ratio was 55.0% in 2024 and HUF 4,562,393 million in 2025"."""
    path = Path(shutil.copy(DATABASE, tmp_path / "failed.duckdb"))
    with duckdb.connect(str(path)) as db:
        db.execute("UPDATE facts SET status = 'failed' WHERE item = 'total_assets' AND year = 2025")
    step = {"asks": "", "kind": "figure", "company": "MOL", "name": "equity_ratio"}
    planner = Planner(written(step | {"years": [2024, 2025]}))
    text = Analyst(planner, Store(path)).answer("equity ratio of MOL in 2024, 2025")["answer"].text
    assert "[f1] equity ratio, MOL, 2024\n" in planner.prompts[-1]
    assert "[f2]" not in planner.prompts[-1]
    assert "Total equity, MOL, 2025: HUF 4,562,393 million" in text
    assert "equity ratio for 2025 cannot be calculated" in text
