"""Sums, differences and shares of any lines: the model picks the lines, code does the rest."""

from collections.abc import Mapping
from io import BytesIO
from pathlib import Path

import pytest
from openpyxl import load_workbook

from analyst.graph.build import Analyst
from analyst.graph.state import State
from analyst.store import Store
from analyst.types import Calculation
from analyst.workbook import workbook
from evaluation.plans import write
from tests.graph.scripted import Scripted, written

STORE = Store(Path(__file__).parents[2] / "data" / "analyst.duckdb")
Written = Mapping[str, object]


def line(name: str, year: int = 2025) -> Written:
    return {"line": name, "year": year}


def result(plus: list[Written], minus: list[Written] = [], by: list[Written] = []) -> Written:  # noqa: B006
    return {"plus": plus, "minus": minus, "divided_by": by}


def ask(question: str, *results: Written, missing: list[str] | None = None) -> State:
    plan = written({"asks": question, "kind": "calculation", "years": [2025]})
    formula = {"missing": missing or [], "results": list(results)}
    return Analyst(Scripted(plan, formulas=[formula]), STORE).answer(question)


def only(state: State) -> Calculation:
    (figure,) = state["answer"].figures
    assert isinstance(figure, Calculation)
    return figure


OTHER = result([line("MOL: Other non-current assets"), line("MOL: Other current assets")])


@pytest.mark.req("TL-6")
def test_two_lines_without_a_name_of_their_own_are_added() -> None:
    state = ask("What are MOL's current and non-current 'other' assets in total?", OTHER)
    text = state["answer"].text
    assert "HUF 232,818 million" in text
    for part in ("HUF 76,576 million", "HUF 156,242 million", "PDF page 199"):
        assert part in text
    nodes = [timing.node for timing in state["timings"]]
    assert nodes == ["plan", "facts", "facts", "calculate", "synthesise", "verify"]


@pytest.mark.req("TL-6")
def test_lines_of_two_companies_and_far_apart_pages() -> None:
    both = result(
        [line("MOL: Property, plant and equipment"), line("MVM: Property, plant and equipment")]
    )
    state = ask("What is the property, plant and equipment of MOL and MVM together?", both)
    text = state["answer"].text
    assert "HUF 7,371,005 million" in text
    assert "MOL annual report 2025, PDF page 199" in text
    assert "MVM annual report 2025, PDF page 8" in text
    assert only(state).company == "MOL and MVM"


@pytest.mark.req("TL-6")
@pytest.mark.parametrize(
    ("question", "amount"),
    [
        ("What share of MOL's revenue in 2025 went into staff?", "5.7%"),
        ("How many times MOL's staff costs is its revenue?", "0.06"),
    ],
)
def test_division_is_a_share_or_a_multiple(question: str, amount: str) -> None:
    staff = result([line("MOL: Employee benefits expense")], by=[line("MOL: Net sales")])
    assert only(ask(question, staff)).amount == amount


@pytest.mark.req("TL-6")
def test_payments_count_as_amounts_whatever_their_printed_sign() -> None:
    """Printed (560,059) and (215,057): what is left of 976,803 after both is 201,687."""
    left = result(
        [line("MOL: Cash flows from operations")],
        [line("MOL: Capital expenditures"), line("MOL: Dividends paid to owners of parent")],
    )
    state = ask("What was left of MOL's operating cash flow after capex and dividends?", left)
    assert "HUF 201,687 million" in state["answer"].text


@pytest.mark.req("TL-6")
def test_payments_without_a_name_count_as_amounts_too() -> None:
    net = result([line("MOL: Proceeds from borrowings")], [line("MOL: Repayments of borrowings")])
    assert only(ask("MOL's new borrowings less repayments?", net)).amount == "HUF -61,874 million"


@pytest.mark.req("TL-6")
def test_a_year_beside_another_year() -> None:
    change = result(
        [line("MVM: Staff costs")],
        [line("MVM: Staff costs", 2024)],
    )
    state = ask("By how much did MVM's staff costs differ between 2024 and 2025?", change)
    assert "HUF 51,310 million" in state["answer"].text


@pytest.mark.req("TL-6")
def test_same_sum_for_every_year_that_is_asked_for() -> None:
    state = ask("MOL's current and non-current 'other' assets together in 2024 and 2025?", OTHER)
    amounts = [figure.amount for figure in state["answer"].figures]
    assert amounts == ["HUF 215,807 million", "HUF 232,818 million"]


@pytest.mark.req("TL-6")
def test_nothing_is_added_up_if_a_part_is_missing() -> None:
    """A part from the text has no check, so it is searched for and not added."""
    state = ask(
        "What is MOL's revenue without that of its shops in 2025?",
        result([line("MOL: Net sales")]),
        missing=["revenue of the shops"],
    )
    assert not any(isinstance(f, Calculation) for f in state["answer"].figures)
    assert [step.kind for step in state["plan"].steps] == ["fact", "narrative"]
    assert "HUF 8,696,283 million" in state["answer"].text


@pytest.mark.req("TL-6")
def test_one_line_alone_is_looked_up() -> None:
    state = ask(
        "MOL's employee benefits in 2025?", result([line("MOL: Employee benefits expense")])
    )
    assert [step.kind for step in state["plan"].steps] == ["fact"]
    assert "HUF 499,012 million" in state["answer"].text


@pytest.mark.req("TL-6", "UI-6")
def test_sum_is_a_formula_in_the_spreadsheet() -> None:
    question = "What was left of MOL's operating cash flow after capex?"
    left = result([line("MOL: Cash flows from operations")], [line("MOL: Capital expenditures")])
    book = load_workbook(BytesIO(workbook(question, ask(question, left)["answer"])))
    (cell,) = [row[3].value for row in book["Calculations"].iter_rows(min_row=2)]
    assert cell == "=Figures!D2-ABS(Figures!D3)"


@pytest.mark.req("TL-6")
def test_net_cost_that_is_printed_as_a_loss_is_taken_away() -> None:
    """Printed -132,144 under "Net finance costs": 474,369 less this cost is 342,225."""
    left = result([line("MVM: Operating profit")], [line("MVM: Net finance costs")])
    state = ask("What is left of MVM's operating profit after net finance costs?", left)
    assert only(state).amount == "HUF 342,225 million"


@pytest.mark.req("TL-6")
def test_formula_of_a_known_ratio_is_that_ratio() -> None:
    net = result(
        [line("MOL: Long-term debt"), line("MOL: Short-term debt")],
        [line("MOL: Cash and cash equivalents")],
    )
    state = ask("What do MOL's long-term and short-term debt less its cash add up to?", net)
    assert only(state).label == "net debt"


@pytest.mark.req("TL-6")
def test_line_that_no_sum_checks_is_not_calculated_with() -> None:
    per_share = result(
        [line("MOL: Diluted earnings per share attributable to owners of the parent (HUF)")],
        by=[line("MOL: Net sales")],
    )
    state = ask("MOL's diluted earnings per share divided by its sales?", per_share)
    assert not any(isinstance(f, Calculation) for f in state["answer"].figures)
    assert "is not covered by any check" in state["answer"].text


def test_every_line_has_one_name() -> None:
    for company in STORE.companies:
        names = [one.name for one in STORE.lines[company]]
        assert len(names) == len(set(names))
        for one in STORE.lines[company]:
            years = [y for y in STORE.years if STORE.versions(company, one.key, y)]
            assert years, one.name


def test_same_label_in_two_places_gets_its_place_as_well() -> None:
    names = {one.name for one in STORE.lines["MVM"]}
    assert "Derivative financial assets" not in names
    assert "Derivative financial assets (in Non-current assets)" in names
    assert "Derivative financial assets (in Current assets)" in names


@pytest.mark.req("TL-6")
def test_a_known_sum_can_be_a_part_and_is_shown_line_by_line() -> None:
    left = result([line("MOL: free cash flow")], [line("MOL: Dividends paid to owners of parent")])
    state = ask("What was MOL's free cash flow after dividends to the owners?", left)
    assert only(state).amount == "HUF 201,687 million"
    assert len(only(state).inputs) == 3


@pytest.mark.req("TL-6")
def test_something_is_divided_by_a_known_sum() -> None:
    """Net debt has a part that is taken away, also below the line."""
    share = result([line("MOL: Dividends paid to owners of parent")], by=[line("MOL: net debt")])
    figure = only(ask("How large is MOL's dividend as a share of its net debt?", share))
    assert figure.amount == "31.9%"
    book = workbook(
        "", ask("How large is MOL's dividend as a share of its net debt?", share)["answer"]
    )
    cells = load_workbook(BytesIO(book))["Calculations"]
    assert cells["D2"].value == "=(ABS(Figures!D2))/(Figures!D3+Figures!D4-Figures!D5)"


@pytest.mark.req("GR-1")
def test_name_the_model_gave_a_printed_line_is_replaced_by_the_line() -> None:
    """Asked for intangible assets, it once took interest paid."""
    plan = written(
        {
            "asks": "intangible assets",
            "kind": "figure",
            "company": "MOL",
            "name": "interest_paid",
            "years": [2025],
        }
    )
    state = Analyst(Scripted(plan), STORE).answer("What were MOL's intangible assets in 2025?")
    assert "HUF 486,175 million" in state["answer"].text


def kinds(state: State) -> list[str]:
    return [step.kind for step in state["plan"].steps]


@pytest.mark.req("TL-6")
@pytest.mark.parametrize(
    ("question", "formula"),
    [
        # a total and its own part: the debt would count twice
        (
            "Which loans does MOL have to pay back within a year, together with other debt?",
            result([line("MOL: Short-term debt"), line("MOL: Total current liabilities")]),
        ),
        # lines the question does not name in any words
        (
            "What would belong to MVM's shareholders after paying everything it owes?",
            result([line("MVM: Total assets")], [line("MVM: Goodwill")]),
        ),
        (
            "Which company has more inventories and receivables together?",
            result([line("MOL: Total current assets"), line("MVM: Total assets")]),
        ),
    ],
)
def test_lines_that_do_not_fit_the_question_are_not_calculated_with(
    question: str, formula: Written
) -> None:
    state = ask(question, formula)
    assert "calculation" not in kinds(state)
    assert "narrative" in kinds(state), "the text may say it"


@pytest.mark.req("TL-6")
def test_line_on_both_sides_is_no_calculation_but_the_figures_are_given() -> None:
    both = result(
        [line("MOL: Trade and other receivables"), line("MOL: Inventories")],
        [line("MOL: Inventories")],
    )
    state = ask("How much bigger were MOL's receivables than its inventories?", both)
    assert kinds(state) == ["fact", "fact"]


@pytest.mark.req("TL-6")
def test_one_line_the_question_does_not_name_is_pointed_out() -> None:
    left = result([line("MOL: Net sales")], [line("MOL: Other operating expenses")])
    text = ask("What was left of MOL's revenue after overheads?", left)["answer"].text
    assert "HUF 8,096,874 million" in text
    assert "Your question does not name this line, so check it: Other operating expenses." in text


@pytest.mark.req("TL-6")
@pytest.mark.parametrize(
    ("question", "name"),
    [
        ("What did MOL pay its staff in 2025, less its other operating income?", "Employee"),
        ("What does MOL owe suppliers, plus its inventories?", "Trade and other payables"),
    ],
)
def test_usual_words_for_a_line_name_it(question: str, name: str) -> None:
    printed = next(one.name for one in STORE.lines["MOL"] if one.name.startswith(name))
    other = "MOL: Inventories" if "inventories" in question else "MOL: Other operating income"
    text = ask(question, result([line(f"MOL: {printed}"), line(other)]))["answer"].text
    assert "does not name" not in text


@pytest.mark.req("TL-6")
def test_part_that_was_picked_is_not_missing() -> None:
    """The model listed "dividends for owners of parent" as missing and picked the line too."""
    share = result(
        [line("MOL: Dividends paid to owners of parent")],
        by=[line("MOL: Cash flows from operations")],
    )
    question = "What part of MOL's operating cash flow went to dividends for the owners?"
    state = ask(question, share, missing=["dividends for owners", "operating cash flow"])
    assert only(state).amount == "22.0%"


@pytest.mark.req("TL-6")
def test_line_that_only_stands_for_the_missing_part_is_not_shown() -> None:
    per_head = result([line("MVM: Sales revenue"), line("MVM: Total equity and liabilities")])
    state = ask("How much revenue did MVM make for each worker?", per_head, missing=["workers"])
    assert kinds(state) == ["fact", "narrative"]


def searched(topic: str, company: str = "MOL") -> Written:
    return {
        "asks": topic,
        "kind": "narrative",
        "company": company,
        "topic": topic,
        "years": [2025],
    }


@pytest.mark.req("TL-6", "GR-1")
def test_amount_the_model_wants_to_search_for_is_first_looked_for_in_the_statements() -> None:
    topic = "total current and non-current 'other' assets"
    formula = {"missing": [], "results": [OTHER]}
    llm = Scripted(written(searched(topic)), formulas=[formula])
    question = "What were MOL's total current and non-current 'other' assets in 2025?"
    assert "HUF 232,818 million" in Analyst(llm, STORE).answer(question)["answer"].text


@pytest.mark.req("TL-6", "GR-1")
def test_single_line_does_not_replace_a_search_it_may_not_answer() -> None:
    formula = {"missing": [], "results": [result([line("MOL: Long-term debt")])]}
    llm = Scripted(written(searched("maturity of long-term debt")), formulas=[formula])
    question = "What is the maturity of MOL's long-term debt?"
    assert kinds(Analyst(llm, STORE).answer(question)) == ["narrative"]


def test_question_about_reasons_is_not_looked_for_in_the_statements() -> None:
    llm = Scripted(written(searched("reasons for the fall in revenue")))
    state = Analyst(llm, STORE).answer("Why did MOL's revenue fall?")
    assert kinds(state) == ["narrative"]


@pytest.mark.req("TL-6", "TL-2")
@pytest.mark.parametrize("kind", ["calculation", "narrative"])
def test_name_of_a_ratio_is_that_ratio_for_each_company(kind: str) -> None:
    """For "leverage" the model once put twelve lines of debt together."""
    steps = [searched("leverage", name) for name in ("MOL", "MVM")]
    if kind == "calculation":
        steps = [{"asks": "leverage", "kind": "calculation"}]
    question = "What is the leverage of MOL and MVM in 2025?"
    state = Analyst(Scripted(written(*steps)), STORE).answer(question)
    assert kinds(state) == ["ratio", "ratio"]
    assert "net debt to EBITDA" in state["answer"].text


@pytest.mark.req("TL-6")
@pytest.mark.parametrize(
    ("question", "picked", "label"),
    [
        (
            "MOL's current and non-current 'other' assets in total, less its inventories?",
            "Other current financial assets",
            "Other current assets",
        ),
        ("MOL's equity less its inventories?", "Equity attributable to owners of parent", "equity"),
        # The question names the financial ones, so they stay.
        (
            "MOL's other current financial assets less its inventories?",
            "Other current financial assets",
            "Other current financial assets",
        ),
    ],
)
def test_line_in_the_words_of_the_question_beats_a_similar_one(
    question: str, picked: str, label: str
) -> None:
    formula = result([line(f"MOL: {picked}")], [line("MOL: Inventories")])
    assert only(ask(question, formula)).label == f"{label} - inventories"


@pytest.mark.req("TL-6", "GR-1")
@pytest.mark.parametrize(
    ("question", "asks", "formula", "steps"),
    [
        # What the model wrote for questions the app answered well before it could calculate
        (
            "Is MVM's debt higher than its equity in 2025?",
            "is debt higher than equity",
            result([line("MVM: Total equity and liabilities")], [line("MVM: Equity")]),
            ["fact MVM equity 2025", "ratio MVM total_debt 2025"],
        ),
        (
            "Which of the two had the higher operating margin in 2025?",
            "higher operating margin",
            result(
                [line("MOL: Profit from operation"), line("MVM: Operating profit")],
                [line("MOL: Total operating expenses"), line("MVM: Operating expenses")],
                [line("MOL: Net sales"), line("MVM: Sales revenue")],
            ),
            ["ratio MOL operating_margin 2025", "ratio MVM operating_margin 2025"],
        ),
        (
            "MOL ffo / net debt 2025",
            "ffo / net debt",
            result([line("MOL: free cash flow")], by=[line("MOL: net debt")]),
            ["ratio MOL net_debt 2025"],
        ),
        (
            "average equity of MVM for 2024 and 2025",
            "average equity",
            result([line("MVM: Equity"), line("MVM: Equity", 2024)]),
            ["fact MVM equity 2024 2025"],
        ),
        (
            "What are MOL's current and non-current provisions?",
            "current and non-current provisions",
            result([line("MOL: Current provisions"), line("MOL: Non-current provisions")]),
            ["fact MOL Current provisions 2025", "fact MOL Non-current provisions 2025"],
        ),
    ],
)
def test_question_that_asks_for_no_calculation_gets_none(
    question: str, asks: str, formula: Written, steps: list[str]
) -> None:
    llm = Scripted(
        written({"asks": asks, "kind": "calculation"}), formulas=[{"results": [formula]}]
    )
    assert write(Analyst(llm, STORE).answer(question)["plan"].steps) == steps


@pytest.mark.req("TL-6")
def test_model_gets_the_lines_in_the_same_order_each_time() -> None:
    """Else the same question can get another answer, and no recording fits."""
    path = Path(__file__).parents[2] / "data" / "analyst.duckdb"
    orders = {tuple(line.name for line in Store(path).lines["MVM"]) for _ in range(12)}
    assert len(orders) == 1
