"""What becomes of a draft of the model, for questions as people write them.

The drafts are what the real model wrote, or close to it. They made the app give the figure of
another year or company than was asked for, or refuse a question it could have answered.
"""

from pathlib import Path

import pytest

from analyst.config import Settings
from analyst.graph.nodes import Nodes
from analyst.llm import LLM, Reply
from analyst.plans import Draft, FactStep
from analyst.rag.graph import Searcher
from analyst.rag.rerank import Reranker
from analyst.store import Store
from evaluation.plans import write

DATABASE = Path(__file__).parents[2] / "data" / "analyst.duckdb"
STORE = Store(DATABASE)


class Planner(LLM):
    def __init__(self, draft: Draft) -> None:
        super().__init__(Settings(ollama_url="http://127.0.0.1:9"))
        self.draft = draft

    def complete(self, prompt: str, schema: type | None = None) -> Reply:  # type: ignore[type-arg]
        assert schema
        if schema.__name__ == "Formula":  # none of the lines fits
            nothing = {"calculation": "", "results": [], "missing": []}
            return Reply(schema.model_validate(nothing), ())  # type: ignore[attr-defined]
        return Reply(schema.model_validate(self.draft.model_dump()), ())  # type: ignore[attr-defined]


def draft(steps: str, period: str = "", others: str = "") -> Draft:
    """Read "figure MOL cash 2025; narrative MVM 2024 2025; outside dividend"."""
    written: list[dict[str, object]] = []
    for step in filter(None, steps.split("; ")):
        kind, *rest = step.split()
        if kind == "outside":
            written.append({"asks": " ".join(rest), "kind": kind})
            continue
        years = [int(word) for word in rest if word.isdigit()]
        words = [word for word in rest[1:] if not word.isdigit()]
        key = "topic" if kind == "narrative" else "name"
        value = " ".join(words) if kind == "narrative" else words[-1]
        asks = words[0].replace("~", " ") if kind != "narrative" else "why"
        written.append({"asks": asks, "kind": kind, "company": rest[0], key: value, "years": years})
    return Draft.model_validate(
        {
            "period": period,
            "other_companies": others.split(", ") if others else [],
            "steps": written,
        }
    )


def nodes(llm: LLM, store: Store) -> Nodes:
    return Nodes(llm, store, Searcher(llm, Reranker(llm.settings), store))


def planned(question: str, written: Draft, store: Store = STORE) -> tuple[list[str], str]:
    """The steps, and the text of a refusal."""
    state, _ = nodes(Planner(written), store).plan({"question": question})
    if "answer" in state:
        return [], state["answer"].text
    return write(state["plan"].steps), ""


@pytest.mark.parametrize(
    ("question", "written", "steps"),
    [
        # The year was typed, only the model quotes it in other words.
        (
            "mvm fixed assets 2024",
            draft("figure MVM property_plant_equipment 2024", "in 2024"),
            ["fact MVM property_plant_equipment 2024"],
        ),
        # The model stops too early, although the question says up to when.
        (
            "MOL trade payables change since 2023",
            draft("change MOL payables 2023 2024", "since 2023"),
            ["change MOL payables 2023 2024 2025"],
        ),
        (
            "What was MOL's equity in\n2024?",
            draft("figure MOL equity 2024", "in 2024"),
            ["fact MOL equity 2024"],
        ),
        (
            "MOL equity 2023 &  2024",
            draft("figure MOL equity 2023 2024", "2023 & 2024"),
            ["fact MOL equity 2023 2024"],
        ),
        (
            "MOL equity FY24",
            draft("figure MOL equity 2023", "FY24"),
            ["fact MOL equity 2024"],
        ),
        (
            "MVM cash 2024/25",
            draft("figure MVM cash 2024 2025", "2024/25"),
            ["fact MVM cash 2024 2025"],
        ),
        (
            "How did MVM's revenue change in 2024-25?",
            draft("change MVM revenue 2024 2025", "2024-25"),
            ["change MVM revenue 2024 2025"],
        ),
        (
            "MVM cash FY24–25",  # noqa: RUF001
            draft("figure MVM cash 2024 2025", "FY24-25"),
            ["fact MVM cash 2024 2025"],
        ),
        (
            "MOL cash on 2024-12-31",
            draft("figure MOL cash 2024", "2024-12-31"),
            ["fact MOL cash 2024"],
        ),
        # No year, so the latest one, unless words name a period.
        ("cash MOL", draft("figure MOL cash 2023 2024 2025", "none"), ["fact MOL cash 2025"]),
        (
            "mol cash in the last two years",
            draft("figure MOL cash 2024 2025", "over the last two years"),
            ["fact MOL cash 2024 2025"],
        ),
        # A change within one year is the change since the year before, also in the first year.
        (
            "How did MOL's revenue change in 2023?",
            draft("change MOL revenue 2023 2024", "in 2023"),
            ["change MOL revenue 2022 2023"],
        ),
        (
            "How did MOL's revenue change in 2024?",
            draft("change MOL revenue 2024", "in 2024"),
            ["change MOL revenue 2023 2024"],
        ),
        (
            "Has MOL's net margin improved in 2025?",
            draft("figure MOL net_margin 2024 2025", "improved in 2025"),
            ["ratio MOL net_margin 2024 2025"],
        ),
        # Both companies are meant.
        (
            "is mol's leverage higher than mvms",
            draft("figure MOL net_debt_to_ebitda 2025; figure MVM net_debt_to_ebitda 2025"),
            ["ratio MOL net_debt_to_ebitda 2025", "ratio MVM net_debt_to_ebitda 2025"],
        ),
        (
            "How do the two companies compare with OMV on equity in 2025?",
            draft("figure MOL equity 2025; figure MVM equity 2025", "in 2025", "OMV"),
            ["fact MOL equity 2025", "fact MVM equity 2025"],
        ),
        # The reports do say something about these.
        ("MOL dividend 2025", draft("outside dividend", "2025"), ["narrative MOL 2025"]),
        ("whats MOLs credit rating", draft("outside credit rating"), ["narrative MOL 2025"]),
        # EBIT is the operating profit, not EBITDA.
        (
            "mol ebit 2024",
            draft("figure MOL ebit ebitda 2024", "2024"),
            ["fact MOL operating_profit 2024"],
        ),
        (
            "mvm ebit margin 2025",
            draft("figure MVM ebit ebitda_margin 2025", "2025"),
            ["ratio MVM operating_margin 2025"],
        ),
        (
            "what drove mol ebit in 2025",
            draft("change MOL what~drove ebitda 2024 2025", "in 2025"),
            ["change MOL operating_profit 2024 2025"],
        ),
        (
            "mol ebit and ebitda 2025",
            draft("figure MOL ebit operating_profit 2025; figure MOL ebitda ebitda 2025", "2025"),
            ["fact MOL operating_profit 2025", "ratio MOL ebitda 2025"],
        ),
        # No line and no ratio is what was asked for, so the text is searched.
        (
            "mvm gross margin 2025",
            draft("figure MVM gross~margin operating_margin 2025", "2025"),
            ["narrative MVM 2025"],
        ),
        (
            "interest expense mol 2025",
            draft("figure MOL interest~expense finance_costs 2025", "2025"),
            ["narrative MOL 2025"],
        ),
        (
            "free cash flow after dividends mol 2025",
            draft("figure MOL free~cash~flow~after~dividends free_cash_flow 2025", "2025"),
            ["narrative MOL 2025"],
        ),
        (
            "interest cover ebit based mol 2025",
            draft("figure MOL interest~cover~ebit~based ebitda_to_interest_paid 2025", "2025"),
            ["narrative MOL 2025"],
        ),
        # Up or down needs two years, also if the question names none.
        (
            "mol capex up or down?",
            draft("figure MOL capital_expenditure 2025"),
            ["change MOL capital_expenditure 2024 2025"],
        ),
        (
            "is mvm net debt rising",
            draft("figure MVM net_debt 2025"),
            ["ratio MVM net_debt 2024 2025"],
        ),
        # The group is no other company.
        (
            "What was the Group's revenue in 2025?",
            draft("figure MOL revenue 2025; figure MVM revenue 2025", "in 2025"),
            ["fact MOL revenue 2025", "fact MVM revenue 2025"],
        ),
        (
            "Is The Company's FY2025's equity high?",
            draft("figure MOL equity 2025; figure MVM equity 2025", "FY2025"),
            ["fact MOL equity 2025", "fact MVM equity 2025"],
        ),
        # The figure of another year is not taken in place of the one asked for.
        (
            "What was MOL's revenue in 2019, and why did it fall?",
            draft("figure MOL revenue 2024 2025; narrative MOL fall 2025", "in 2019"),
            ["narrative MOL 2025"],
        ),
        (
            "Why was MVM's first half of 2025 weak, and what was the profit?",
            draft("narrative MVM weak 2025; figure MVM net_profit 2025", "first half of 2025"),
            ["narrative MVM 2025"],
        ),
    ],
)
def test_the_right_steps_come_out(question: str, written: Draft, steps: list[str]) -> None:
    assert planned(question, written) == (steps, "")


NOT_COVERED = "The reports I have do not cover "


@pytest.mark.req("GR-2", "GR-6")
@pytest.mark.parametrize(
    ("question", "written", "text"),
    [
        ("MOL equity FY2022", draft("figure MOL equity 2023", "FY2022"), NOT_COVERED + "2022."),
        ("MOL equity FY22", draft("figure MOL equity 2023", "FY22"), NOT_COVERED + "2022."),
        (
            "MVM revenue 2019Q4",
            draft("figure MVM revenue 2024 2025", "2019Q4"),
            NOT_COVERED + "Q4 and 2019.",
        ),
        (
            "How did MOL's revenue change from 2019 to 2021?",
            draft("change MOL revenue 2023 2024 2025", "from 2019 to 2021"),
            NOT_COVERED + "2019 and 2021.",
        ),
        (
            "MVM profit in first half of 2024",
            draft("figure MVM net_profit 2024", "first half of 2024"),
            NOT_COVERED + "first half.",
        ),
        (
            "What was OMV's revenue?",
            draft("figure MOL revenue 2025", "", "OMV"),
            NOT_COVERED + "OMV.",
        ),
        # The model keeps quiet about the other company.
        (
            "What was OMV's revenue in 2024?",
            draft("figure MOL revenue 2024; figure MVM revenue 2024", "in 2024"),
            NOT_COVERED + "OMV.",
        ),
        (
            "Is OTP Bank's equity higher in 2024?",
            draft("figure MOL equity 2024", "in 2024"),
            NOT_COVERED + "OTP Bank.",
        ),
        # No company of the reports is named, and the model takes one without saying so.
        (
            "Magyar Telekom net profit 2025",
            draft("figure MOL net_profit 2025", "2025"),
            "Please name the company. I have reports of MOL and MVM.",
        ),
        (
            "Should I buy MOL shares?",
            draft("outside buy MOL shares"),
            "I cannot answer this from the reports I have.",
        ),
    ],
)
def test_question_is_refused_with_the_reason(question: str, written: Draft, text: str) -> None:
    steps, answer = planned(question, written)
    assert steps == []
    assert answer.startswith(text), answer


@pytest.mark.req("GR-6")
@pytest.mark.parametrize(
    ("question", "written", "missing"),
    [
        (
            "What does MOL's 2019 report say about climate risks?",
            draft("narrative MOL climate risks 2025", "2019"),
            ["2019"],
        ),
        ("What is MOL planning for 2030?", draft("narrative MOL plans 2025", "2030"), []),
        (
            "how much did mol pay for the OMV Slovenia acquisition",
            draft("narrative MOL acquisition of OMV Slovenia 2025", "", "OMV"),
            [],
        ),
        (
            "Cash of MOL and OMV since 2019",
            draft("figure MOL cash 2023 2024 2025", "since 2019", "OMV"),
            ["OMV", "2019"],
        ),
        (
            "Is a quarter of MOL's total assets equity?",
            draft("figure MOL equity 2025", ""),
            [],
        ),
        (
            "If HUF 2000 million were paid out, how much of MOL's cash in 2025 would be left?",
            draft("figure MOL cash 2025", "in 2025"),
            [],
        ),
    ],
)
def test_what_is_missing_is_named_beside_the_answer(
    question: str, written: Draft, missing: list[str]
) -> None:
    state, _ = nodes(Planner(written), STORE).plan({"question": question})
    assert "answer" not in state
    assert state["plan"].not_covered == missing


@pytest.mark.req("GR-2", "GR-6")
@pytest.mark.parametrize("period", ["in the third quarter of 2025", "for a quarter of 2025"])
def test_figure_for_a_quarter_is_refused(period: str) -> None:
    planner = Planner(draft("figure MOL cash 2025", "2025"))
    state, _ = nodes(planner, STORE).plan({"question": f"MOL's cash {period}"})
    assert (state["plan"].refusal, state["plan"].not_covered) == ("not_covered", ["quarter"])


@pytest.mark.req("GR-2", "GR-6")
@pytest.mark.parametrize(
    ("asked", "part"),
    [
        ("revenue in the first nine months of 2025", "first nine months"),
        ("revenue 9M 2025", "9M"),
        ("revenue for the 6 months to June 2025", "6 months"),
        ("revenue year to date 2025", "year to date"),
        ("monthly revenue in 2025", "monthly"),
        ("net profit in March 2025", "March 2025"),
        ("net profit in May", "May"),
        ("net profit for Sep-25", "Sep-25"),
        ("revenue in December 2025", "December 2025"),
        ("cash at 30 June 2025", "30 June 2025"),
        ("cash on June 30, 2025", "June 30, 2025"),
        ("cash at 30.06.2025", "30 June 2025"),
        ("cash at 2025-06-30", "30 June 2025"),
        ("cash on 15 December 2025", "15 December 2025"),
        ("cash at the end of September 2025", "September 2025"),
        ("cash in mid-2025", "mid-2025"),
        ("equity at the beginning of 2025", "beginning of 2025"),
        ("equity on 1 January 2025", "1 January 2025"),
        ("opening cash in 2025", "opening cash"),
        # Found when somebody tried to break the rules.
        ("revenue Jan-Sep 2025", "Sep 2025"),
        ("cash at 30-Jun-25", "30 Jun 2025"),
        ("profit after tax in March 2025", "March 2025"),
        ("nine-month net profit 2025", "nine-month"),
        ("revenue in the first three quarters of 2025", "first three quarters"),
        ("cash at 30.06.25", "30 June 2025"),
        ("June revenue 2025", "June revenue"),
        ("revenue 2025-06", "2025-06"),
        ("revenue in early 2025", "early 2025"),
        ("semi-annual revenue 2025", "semi-annual"),
        ("average revenue per month in 2025", "per month"),
        ("cash generated in December 2025", "December 2025"),
        ("cash on Dec 30, 2025", "Dec 30, 2025"),
        ("cash after the dividend at 30 June 2025", "30 June 2025"),
        ("cash 2025 June", "2025 June"),
        ("revenue in summer 2025", "summer 2025"),
        ("revenue during the summer months of 2025", "summer months of 2025"),
        ("revenue 6 mths 2025", "6 mths"),
        ("March revenue 2025", "March revenue"),
        ("interim profit 2025", "interim profit"),
        ("weekly revenue 2025", "weekly revenue"),
        ("cash in June 2025 after the refinery fire", "June 2025"),
        ("net profit in October 2025, despite the fire", "October 2025"),
        ("cash in the half year beginning 1 January 2025", "half year"),
        ("revenue in nine months of the financial year starting 1 January 2025", "nine months"),
        ("revenue in the year starting 1 July 2025", "1 July 2025"),
    ],
)
def test_no_figure_of_the_year_for_a_part_of_it(asked: str, part: str) -> None:
    written = draft("figure MVM cash 2025", "2025")
    state, _ = nodes(Planner(written), STORE).plan({"question": f"What was MVM's {asked}?"})
    assert state["plan"].refusal == "not_covered"
    assert state["plan"].not_covered[0] == part
    assert "The statements have full years and their last day only." in state["answer"].text


@pytest.mark.req("GR-2")
@pytest.mark.parametrize(
    "asked",
    [
        "cash at 31.12.2024",
        "cash at 31. 12. 2024.",
        "cash at 2024.12.31",
        "cash at 12/31/2024",
        "cash on December 31, 2024",
        "cash at the end of December 2024",
        "cash in December 2024",
        "cash YE24",
        "cash Dec-24",
        "revenue from 1 January to 31 December 2024",
        "revenue 01.01.2024 - 31.12.2024",
        "revenue January to December 2024",
        "revenue in the twelve months to 31 December 2024",
        "debt that may be repaid in 2024",
        "revenue after the outage in March 2024",
        "revenue for the 12 months ended 31 December 2024",
        "12-month revenue 2024",
        "debt due within 12 months of 31 December 2024",
        "debt due within 6 months of the reporting date 2024",
        "revenue in 2024 despite the October 2024 fire",
        "net profit for 2024, as published in March",
        "cash 2024, and is it above HUF 819M",
        "cash 31.12.24",
        "revenue YE 31 December 2024",
        "revenue 01-Jan-2024 to 31-Dec-2024",
        "revenue for the year ending in December 2024",
        "cash Dec 24",
        "cash 2024/12",
        "revenue in the financial year starting 1 January 2024",
        "revenue in the year beginning January 2024",
    ],
)
def test_end_of_a_year_and_a_whole_year_are_no_part_of_it(asked: str) -> None:
    written = draft("figure MVM cash 2024 2025", "2024 or later")
    assert planned(f"What was MVM's {asked}?", written) == (["fact MVM cash 2024"], "")


@pytest.mark.req("GR-2", "GR-6")
def test_date_in_a_year_without_figures_is_refused() -> None:
    steps, answer = planned(
        "What were MVM's total assets at 31.12.2022?",
        draft("figure MVM total_assets 2023", "31.12.2022"),
    )
    assert steps == []
    assert answer.startswith(NOT_COVERED + "2022.")


@pytest.mark.req("GR-6")
def test_last_month_of_a_year_is_no_second_year() -> None:
    written = draft("figure MOL cash 2025", "2025")
    state, _ = nodes(Planner(written), STORE).plan({"question": "MOL cash 2025/12"})
    assert state["plan"].not_covered == [], "2012 was named as missing"


@pytest.mark.req("GR-2", "GR-6")
def test_change_from_a_date_without_figures_names_it() -> None:
    written = draft("change MOL cash 2023 2024", "from 31.12.2022 to 31.12.2024")
    question = "How did MOL's cash change from 31.12.2022 to 31.12.2024?"
    state, _ = nodes(Planner(written), STORE).plan({"question": question})
    assert state["plan"].not_covered == ["2022"]


@pytest.mark.req("GR-2")
@pytest.mark.parametrize(
    "asked",
    [
        "since the beginning of 2025",
        "since 1 January 2025",
        "from the beginning to the end of 2025",
        "between the start of 2025 and the end of 2025",
        "from the start of 2025",
    ],
)
def test_change_within_a_year_begins_where_the_year_before_ended(asked: str) -> None:
    written = draft("change MVM cash 2025", "2025")
    steps, answer = planned(f"How did MVM's cash change {asked}?", written)
    assert (steps, answer) == (["change MVM cash 2024 2025"], "")


@pytest.mark.req("GR-2")
@pytest.mark.parametrize(
    "question",
    [
        "Did MOL have more cash at the end of 2025 than at the beginning of 2025?",
        "MOL closing vs opening cash 2025",
    ],
)
def test_beginning_and_end_of_a_year_are_two_figures(question: str) -> None:
    written = draft("figure MOL cash 2024 2025", "2025")
    assert planned(question, written) == (["fact MOL cash 2024 2025"], "")


@pytest.mark.req("GR-2")
@pytest.mark.parametrize("since", ["from 1 January 2024 to 31 December 2025", "since January 2024"])
def test_balance_since_january_begins_with_the_end_of_the_year_before(since: str) -> None:
    written = draft("change MOL cash 2024 2025", "2024 and 2025")
    steps, _ = planned(f"How did MOL's cash change {since}?", written)
    assert steps == ["change MOL cash 2023 2024 2025"]
    written = draft("change MOL revenue 2024 2025", "2024 and 2025")
    steps, _ = planned(f"How did MOL's revenue change {since}?", written)
    assert steps == ["change MOL revenue 2024 2025"]


@pytest.mark.req("GR-2")
@pytest.mark.parametrize(
    "asked",
    [
        "average capex on fixed assets from 1 January 2024 to 31 December 2025",
        "total debt repaid from 1 January 2024 to 31 December 2025",
        "cash flow from operations since 1 January 2024",
    ],
)
def test_what_flows_begins_in_january_whatever_else_is_named(asked: str) -> None:
    written = draft("figure MOL capital_expenditure 2024 2025", "2024 and 2025")
    steps, _ = planned(f"What was MOL's {asked}?", written)
    assert steps == ["fact MOL capital_expenditure 2024 2025"]


@pytest.mark.req("GR-2")
@pytest.mark.parametrize(
    "question",
    [
        "How did MOL's cash change from 1 January 2024 to 31 December 2025 after the dividends?",
        "How much did MOL's cash rise from 1 January 2024 to 31 December 2025, and its capex?",
        "How did MOL's cash develop since January 2024, and did it repay any debt?",
    ],
)
def test_change_of_a_balance_keeps_its_beginning_beside_a_flow(question: str) -> None:
    steps, _ = planned(question, draft("change MOL cash 2024 2025", "2024 and 2025"))
    assert steps == ["change MOL cash 2023 2024 2025"]


@pytest.mark.req("GR-2")
@pytest.mark.parametrize(
    "question",
    [
        "MOL's net debt in 2025 after the sale of assets in June 2025",
        "What effect did the sale of assets in June 2025 have on MOL's net debt in 2025?",
        "How did the drop in sales in March 2025 affect MOL's net debt?",
    ],
)
def test_event_that_is_an_amount_does_not_take_the_figure_away(question: str) -> None:
    steps, text = planned(question, draft("figure MOL net_debt 2025", "2025"))
    assert (steps, text) == (["ratio MOL net_debt 2025"], "")


class Other(Store):
    """The same database, as if it held other reports."""

    def __init__(self, reports: dict[str, tuple[int, ...]], years: tuple[int, ...]) -> None:
        super().__init__(DATABASE)
        self.reports = reports
        self.companies = list(reports)
        self.years = list(years)
        self.report_years = sorted({year for found in reports.values() for year in found})


@pytest.mark.req("ING-11")
def test_latest_year_is_the_latest_of_this_company() -> None:
    store = Other({"MOL": (2024, 2025), "MVM": (2025, 2026)}, (2023, 2024, 2025, 2026))
    assert planned("cash MOL", draft("figure MOL cash 2026"), store)[0] == ["fact MOL cash 2025"]
    assert planned("cash MVM", draft("figure MVM cash 2025"), store)[0] == ["fact MVM cash 2026"]


@pytest.mark.req("ING-11")
def test_company_with_two_words_in_its_name_is_found() -> None:
    store = Other({"MOL": (2025,), "Magyar Telekom": (2025,)}, (2024, 2025))
    written = Draft.model_validate(
        {
            "period": "in 2025",
            "other_companies": [],
            "steps": [
                {"asks": "", "kind": "figure", "company": name, "name": "equity", "years": [2025]}
                for name in store.companies
            ],
        }
    )
    question = "Equity of MOL and Magyar Telekom in 2025"
    assert len(planned(question, written, store)[0]) == 2
    assert planned("Magyar Telekom?", written, store)[1].startswith("That is not a question")


@pytest.mark.req("ING-11")
def test_six_years_are_no_problem() -> None:
    years = tuple(range(2020, 2026))
    store = Other({"MOL": years}, years)
    written = draft("figure MOL cash 2020 2021 2022 2023 2024; figure MOL cash 2025", "since 2020")
    assert planned("Cash of MOL since 2020", written, store)[0] == [
        "fact MOL cash 2020 2021 2022 2023 2024 2025"
    ]


@pytest.mark.req("GR-1")
@pytest.mark.parametrize(
    ("question", "steps", "plan"),
    [
        # the text was searched for something the statements have
        ("What was MVM's turnover in 2025?", "narrative MVM revenue 2025", "fact MVM revenue 2025"),
        ("How much was MVM's turnover?", "narrative MVM turnover 2025", "fact MVM revenue 2025"),
        (
            "How much cash did MVM actually hand over to the tax office in 2025?",
            "narrative MVM income tax paid 2025",
            "fact MVM income_tax_paid 2025",
        ),
        # but not if the text is what is asked for, or a part of the line
        (
            "What does MVM say about its revenue in 2025?",
            "narrative MVM revenue 2025",
            "narrative MVM 2025",
        ),
        (
            "What was MVM's revenue by division in 2025?",
            "narrative MVM revenue by division 2025",
            "narrative MVM 2025",
        ),
        ("Why did MVM's revenue fall?", "narrative MVM revenue 2025", "narrative MVM 2025"),
    ],
)
def test_a_line_of_the_statements_is_not_searched_for_in_the_text(
    question: str, steps: str, plan: str
) -> None:
    assert planned(question, draft(steps))[0] == [plan]


def test_line_without_a_name_in_the_app_is_looked_up_under_its_printed_name() -> None:
    planner = Planner(draft("narrative MVM staff costs 2025"))
    state, _ = nodes(planner, STORE).plan({"question": "What were MVM's staff costs in 2025?"})
    (step,) = state["plan"].steps
    assert isinstance(step, FactStep)
    assert STORE.versions("MVM", step.item, 2025)[0].printed == "387,166"


@pytest.mark.req("GR-1")
@pytest.mark.parametrize("words", ["both years", "for the last two years", "in each year"])
def test_two_years_in_words_are_both_years(words: str) -> None:
    question = f"How high is the net debt of MOL, {words}?"
    steps = draft("figure MOL net_debt 2024 2025")
    assert planned(question, steps)[0] == ["ratio MOL net_debt 2024 2025"]


def test_two_years_that_are_named_do_not_bring_the_one_between() -> None:
    steps = draft("figure MOL equity 2023 2025", "2023 and 2025")
    plan, _ = planned("What was MOL's equity in 2023 and 2025?", steps)
    assert plan == ["fact MOL equity 2023 2025"]
    between = draft("figure MOL equity 2023 2025", "between 2023 and 2025")
    plan, _ = planned("What was MOL's equity between 2023 and 2025?", between)
    assert plan == ["fact MOL equity 2023 2024 2025"]


@pytest.mark.parametrize("word", ["drop", "dropped", "jump", "shrink"])
def test_other_words_for_a_direction_need_two_years(word: str) -> None:
    plan, _ = planned(f"Did MOL's revenue {word}?", draft("figure MOL revenue 2025"))
    assert plan == ["change MOL revenue 2024 2025"]
