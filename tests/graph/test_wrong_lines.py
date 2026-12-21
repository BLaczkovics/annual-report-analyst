"""Questions for which the app once took a wrong line, sign or year, or lost a part of the answer.

An independent review found them. The plans and formulas are what a small model can well write.
"""

from collections.abc import Mapping, Sequence
from io import BytesIO
from pathlib import Path

import pytest
from openpyxl import load_workbook

from analyst.graph.build import Analyst
from analyst.graph.state import State
from analyst.llm import Reply, Unavailable
from analyst.store import Store
from analyst.types import Calculation
from analyst.workbook import workbook
from evaluation.plans import write
from tests.graph.scripted import Scripted, written
from tests.graph.test_calculations import line, only, result

STORE = Store(Path(__file__).parents[2] / "data" / "analyst.duckdb")
Written = Mapping[str, object]
CALCULATION = {"kind": "calculation"}


def ask(
    question: str,
    *results: Written,
    steps: Sequence[Written] = (),
    missing: Sequence[str] = (),
    period: str = "",
    others: Sequence[str] = (),
) -> State:
    plan = written(*(steps or [CALCULATION | {"asks": question}]), period=period, others=others)
    formula = {"missing": [*missing], "results": list(results)}
    return Analyst(Scripted(plan, formulas=[formula]), STORE).answer(question)


def search(topic: str, company: str = "MOL") -> Written:
    return {
        "asks": topic,
        "kind": "narrative",
        "company": company,
        "topic": topic,
        "years": [2025],
    }


def figure(name: str, asks: str, *years: int, company: str = "MVM") -> Written:
    return {
        "asks": asks,
        "kind": "figure",
        "company": company,
        "name": name,
        "years": [*(years or (2025,))],
    }


def kinds(state: State) -> list[str]:
    return [step.kind for step in state["plan"].steps]


@pytest.mark.req("TL-6")
@pytest.mark.parametrize(
    ("question", "formula", "amount"),
    [
        # a line that was picked right is not replaced by one with fewer words
        (
            "What did MVM spend on repaying loans and borrowings and on dividends together?",
            result(
                [
                    line("MVM: Repayment of loans and borrowings"),
                    line("MVM: Dividends, interim dividends paid"),
                ]
            ),
            "HUF 1,269,881 million",
        ),
        (
            "What were MVM's goodwill impairments and staff costs together in 2025?",
            result([line("MVM: Impairment of goodwill"), line("MVM: Staff costs")]),
            "HUF 389,649 million",
        ),
        (
            "What share of MVM's total assets are its receivables?",
            result(
                [line("MVM: Trade receivables and other non-derivative financial assets")],
                by=[line("MVM: Total assets")],
            ),
            "14.7%",
        ),
        # what is taken away is an amount, however the report prints it
        (
            "What was left of MOL's operating cash flow after investing activities in 2025?",
            result(
                [line("MOL: Cash flows from operations")],
                [line("MOL: Cash flows used in investing activities")],
            ),
            "HUF 328,449 million",
        ),
        (
            "How much of MVM's operating cash flow went into investing activities, in percent?",
            result(
                [line("MVM: Cash flows from investing activities")],
                by=[line("MVM: Net cash flows from operating activities")],
            ),
            "71.9%",
        ),
        (
            "What do MVM's operating, investing and financing cash flows add up to in total?",
            result(
                [
                    line("MVM: Net cash flows from operating activities"),
                    line("MVM: Cash flows from investing activities"),
                    line("MVM: Cash flows from financing activities"),
                ]
            ),
            "HUF -9,549 million",
        ),
        (
            "What is MVM's interest expense less its interest income in 2025?",
            result([line("MVM: Interest expense")], [line("MVM: Interest income")]),
            "HUF 70,424 million",
        ),
        (
            "What are MVM's staff costs less own performance capitalised in 2025?",
            result([line("MVM: Staff costs")], [line("MVM: Own performance capitalised")]),
            "HUF 222,808 million",
        ),
        # a payment that a total has taken away can be added back
        (
            "What was MOL's operating cash flow before income taxes paid in 2025?",
            result([line("MOL: Cash flows from operations"), line("MOL: Income taxes paid")]),
            "HUF 1,176,828 million",
        ),
        # one line above and below the division
        (
            "By how many percent were MOL's staff costs higher than MVM's in 2025?",
            result(
                [line("MOL: Employee benefits expense")],
                [line("MVM: Staff costs")],
                [line("MVM: Staff costs")],
            ),
            "28.9%",
        ),
        # the unit that is asked for
        (
            "How many times MOL's share capital is its total equity in 2025?",
            result([line("MOL: Total equity")], by=[line("MOL: Share capital")]),
            "57.28",
        ),
        (
            "What percentage of MOL's equity is its long-term and short-term debt in 2025?",
            result(
                [line("MOL: Long-term debt"), line("MOL: Short-term debt")],
                by=[line("MOL: Total equity")],
            ),
            "22.7%",
        ),
        (
            "What is the PP&E of MOL and MVM together in 2025?",
            result(
                [
                    line("MOL: Property, plant and equipment"),
                    line("MVM: Property, plant and equipment"),
                ]
            ),
            "HUF 7,371,005 million",
        ),
    ],
)
def test_result(question: str, formula: Written, amount: str) -> None:
    found = only(ask(question, formula))
    assert found.amount == amount
    book = load_workbook(BytesIO(workbook(question, ask(question, formula)["answer"])))
    assert "Calculations" in book.sheetnames


@pytest.mark.req("TL-6")
@pytest.mark.parametrize(
    ("question", "formula"),
    [
        (
            "What was left of MOL's operating cash flow after income taxes in 2025?",
            result([line("MOL: Cash flows from operations")], [line("MOL: Income taxes paid")]),
        ),
        (
            "What was left of MVM's profit before tax after net finance costs in 2025?",
            result([line("MVM: Profit before tax")], [line("MVM: Net finance costs")]),
        ),
        (
            "What is left of MOL's operating profit after staff costs in 2025?",
            result([line("MOL: Profit from operation")], [line("MOL: Employee benefits expense")]),
        ),
    ],
)
def test_what_a_total_has_already_taken_away_is_not_taken_away_twice(
    question: str, formula: Written
) -> None:
    assert not any(isinstance(f, Calculation) for f in ask(question, formula)["answer"].figures)


@pytest.mark.req("TL-6")
def test_long_and_short_term_loans_are_the_debt() -> None:
    both = result(
        [line("MVM: Non-current loans and borrowings"), line("MVM: Current loans and borrowings")]
    )
    state = ask("What are MVM's long-term and short-term loans and borrowings together?", both)
    assert "HUF 1,561,918 million" in state["answer"].text


@pytest.mark.req("GR-1")
@pytest.mark.parametrize(
    "step",
    [
        figure("total_debt", "loans and borrowings"),
        search("loans and borrowings", "MVM"),
    ],
)
def test_loans_are_not_the_money_borrowed_in_the_year(step: Written) -> None:
    text = ask("What were MVM's loans and borrowings in 2025?", steps=[step])["answer"].text
    assert "HUF 1,561,918 million" in text
    assert "1,185,144" not in text


OPERATING = result([line("MOL: Other operating expenses")])
STAFF = result([line("MVM: Staff costs")])
DEBT = result([line("MOL: Long-term debt"), line("MOL: Short-term debt")])


@pytest.mark.req("GR-1", "TL-6")
@pytest.mark.parametrize(
    ("question", "steps", "formula", "missing"),
    [
        # a short word, or a part of a line, is not the line
        ("What were MOL's R&D costs in 2025?", [search("R&D costs")], OPERATING, ["R&D costs"]),
        ("What were MOL's IT costs in 2025?", [search("IT costs")], OPERATING, []),
        ("What were MOL's CO2 costs in 2025?", [search("CO2 costs")], OPERATING, []),
        (
            "What was MOL's revenue in the UK in 2025?",
            [search("revenue in the UK")],
            result([line("MOL: Net sales")]),
            ["revenue in the UK"],
        ),
        ("How much of MOL's debt is bonds?", [search("bonds")], DEBT, ["bonds"]),
        (
            "What was MOL's current income tax in 2025?",
            [search("current income tax")],
            result([line("MOL: Income tax expense")]),
            [],
        ),
        (
            "What were MOL's advertising costs in 2025?",
            [CALCULATION | {"asks": "advertising costs"}],
            OPERATING,
            [],
        ),
        # people are not their costs
        ("How large was MVM's staff in 2025?", [search("staff", "MVM")], STAFF, []),
        ("What was MVM's staff size in 2025?", [search("staff size", "MVM")], STAFF, []),
        # plans, and what a line is made of or stands for
        ("How much capex does MOL plan for 2026?", [search("capex 2026")], OPERATING, []),
        ("What EBITDA does MOL aim for in 2030?", [search("EBITDA in 2030")], OPERATING, []),
        (
            "What dividends does MOL propose for 2025?",
            [search("dividends for 2025")],
            OPERATING,
            [],
        ),
        (
            "How much will MOL's capital expenditure be next year?",
            [search("capital expenditure")],
            OPERATING,
            [],
        ),
        ("What is MOL's EBITDA target?", [search("EBITDA")], OPERATING, []),
        (
            "What is in MVM's other operating income?",
            [search("other operating income", "MVM")],
            STAFF,
            [],
        ),
        (
            "What makes up MVM's other operating income?",
            [search("other operating income", "MVM")],
            STAFF,
            [],
        ),
        (
            "Who are the lenders of MOL's long-term debt?",
            [search("long-term debt")],
            OPERATING,
            [],
        ),
        ("What is MVM's restricted cash for?", [search("restricted cash", "MVM")], STAFF, []),
        ("How are MOL's inventories valued?", [search("inventories")], OPERATING, []),
        (
            "Which interests in associates and joint ventures does MVM have?",
            [search("interests in associates and joint ventures", "MVM")],
            STAFF,
            [],
        ),
    ],
)
def test_text_is_searched_and_no_other_figure_is_given(
    question: str, steps: list[Written], formula: Written, missing: list[str]
) -> None:
    state = ask(question, formula, steps=steps, missing=missing)
    assert set(kinds(state)) == {"narrative"}


@pytest.mark.req("TL-6")
def test_people_are_not_divided_by_as_money() -> None:
    ratio = result([line("MVM: Sales revenue")], by=[line("MVM: Staff costs")])
    state = ask("How much revenue did MVM make per employee in 2025?", ratio)
    assert "calculation" not in kinds(state)
    assert "narrative" in kinds(state)


@pytest.mark.req("GR-1")
@pytest.mark.parametrize(
    "steps",
    [
        [search("goodwill"), search("goodwill", "MVM")],
        [CALCULATION | {"asks": "goodwill"}],
    ],
)
def test_company_without_the_line_is_not_forgotten(steps: list[Written]) -> None:
    formula = result([line("MVM: Goodwill")])
    state = ask("What was the goodwill of MOL and MVM in 2025?", formula, steps=steps)
    assert sorted(write(state["plan"].steps)) == ["fact MVM Goodwill 2025", "narrative MOL 2025"]


@pytest.mark.req("TL-6")
def test_result_that_does_not_fit_takes_the_others_with_it() -> None:
    """Else the answer had one of the two companies, and not a word about the other one."""
    state = ask(
        "How much did MOL and MVM each spend on staff and running the business together?",
        result([line("MOL: Employee benefits expense"), line("MOL: Other operating expenses")]),
        result(
            [
                line("MVM: Staff costs"),
                line("MVM: Material-type expenses"),
                line("MVM: Other operating expenses"),
            ]
        ),
    )
    assert write(state["plan"].steps) == ["narrative MOL 2025", "narrative MVM 2025"]


OTHERS = [line("MOL: Other current assets", 2024), line("MOL: Other non-current assets", 2024)]


@pytest.mark.req("TL-6")
@pytest.mark.parametrize("words", ["the previous year", "last year"])
def test_year_in_words_is_the_one_the_model_picked(words: str) -> None:
    question = f"What were MOL's current and non-current other assets together in {words}?"
    assert only(ask(question, result(OTHERS), period=words)).amount == "HUF 215,807 million"


@pytest.mark.req("GR-1")
@pytest.mark.parametrize(
    ("question", "period", "step", "years"),
    [
        (
            "What was MVM's net profit in each year?",
            "each year",
            figure("net_profit", "net profit", 2023, 2024, 2025),
            "2023 2024 2025",
        ),
        (
            "What were MVM's staff costs in the last three years?",
            "last three years",
            CALCULATION | {"asks": "staff costs"},
            "2023 2024 2025",
        ),
        (
            "What was MVM's net profit in both years?",
            "both years",
            figure("net_profit", "net profit", 2025),
            "2024 2025",
        ),
    ],
)
def test_years_in_words(question: str, period: str, step: Written, years: str) -> None:
    state = ask(question, STAFF, steps=[step], period=period)
    (found,) = write(state["plan"].steps)
    assert found.endswith(years)


@pytest.mark.req("TL-6", "TL-5")
def test_sum_on_figures_that_were_changed_later_says_so() -> None:
    both = result(
        [line("MVM: Material-type expenses"), line("MVM: Material-type expenses", 2023)],
    )
    both["plus"][0]["year"] = 2024  # type: ignore[index]
    text = ask("What were MVM's material-type expenses in 2023 and 2024 together?", both)
    assert "MVM later changed these lines for 2024: Material-type expenses" in text["answer"].text


@pytest.mark.req("TL-6", "TL-5")
def test_sums_of_years_on_different_bases_say_so() -> None:
    both = result(
        [
            line("MVM: Trade receivables and other non-derivative financial assets"),
            line("MVM: Restricted cash"),
        ]
    )
    question = "What are MVM's receivables and restricted cash together in 2023, 2024 and 2025?"
    text = ask(question, both)["answer"].text
    assert "the years are not fully comparable" in text
    assert text.count("not fully comparable") == 1


@pytest.mark.req("TL-6")
def test_every_line_is_shown_also_behind_many_results() -> None:
    def both(company: str, receivables: str) -> Written:
        return result([line(f"{company}: Inventories"), line(f"{company}: {receivables}")])

    state = ask(
        "What are the inventories and receivables together of MOL and of MVM in 2023, 2024"
        " and 2025?",
        both("MOL", "Trade and other receivables"),
        both("MVM", "Trade receivables and other non-derivative financial assets"),
    )
    assert len(state["answer"].figures) == 6
    assert state["answer"].text.count("worked out from") == 6


@pytest.mark.req("TL-6")
def test_lines_with_the_same_label_can_be_told_apart() -> None:
    both = result(
        [
            line("MVM: Derivative financial assets (in Non-current assets)"),
            line("MVM: Derivative financial assets (in Current assets)"),
        ]
    )
    state = ask(
        "What are MVM's current and non-current derivative financial assets in total?", both
    )
    note = state["answer"].text.split("worked out from")[1]
    assert "(in Non-current assets)" in note
    assert "(in Current assets)" in note


@pytest.mark.req("TL-5", "TL-6")
@pytest.mark.parametrize(
    ("question", "name", "years", "says"),
    [
        (
            "By how much did MVM's net finance costs differ between 2024 and 2025?",
            "MVM: Net finance costs",
            (2025, 2024),
            "MVM's Net finance costs rose by HUF 52,853 million",
        ),
        (
            "By how much did MOL's repayments of borrowings differ between 2024 and 2025?",
            "MOL: Repayments of borrowings",
            (2024, 2025),
            "MOL's Repayments of borrowings fell by HUF 747,588 million",
        ),
    ],
)
def test_change_of_a_payment_is_the_change_of_the_amount(
    question: str, name: str, years: tuple[int, int], says: str
) -> None:
    state = ask(question, result([line(name, years[0])], [line(name, years[1])]))
    assert says in state["answer"].text


@pytest.mark.req("TL-6")
@pytest.mark.parametrize(
    ("question", "formulas"),
    [
        (
            "What do the operating and investing cash flows of MOL and MVM add up to in total,"
            " and which is higher?",
            [
                result([line("MOL: Cash flows used in investing activities")] * 1
                       + [line("MOL: Cash flows used in financing activities")]),
                result([line("MVM: Cash flows from investing activities"),
                        line("MVM: Cash flows from financing activities")]),
            ],
        ),
        (
            "Did the revenue of MOL and MVM together fall from 2024 to 2025?",
            [result([line("MOL: Net sales"), line("MVM: Sales revenue")])],
        ),
    ],
)  # fmt: skip
def test_no_sentence_about_a_formula_that_cannot_be_read(
    question: str, formulas: list[Written]
) -> None:
    text = ask(question, *formulas)["answer"].text
    assert "outflow" not in text
    assert "MOL and MVM's MOL's" not in text


class Gone(Scripted):
    """The server goes away after the plan."""

    def complete(self, prompt: str, schema: type | None = None) -> Reply:  # type: ignore[type-arg]
        if schema and schema.__name__ == "Draft":
            return super().complete(prompt, schema)
        raise Unavailable("no server")


@pytest.mark.req("GR-6")
def test_figures_are_given_although_the_model_is_gone() -> None:
    plan = written(figure("cash", "cash", company="MOL"), search("reasons for the fall in cash"))
    state = Analyst(Gone(plan), STORE).answer("How much cash did MOL have, and why did it fall?")
    assert "HUF 360,767 million" in state["answer"].text


@pytest.mark.req("GR-1", "TL-6")
def test_name_of_quite_another_line_is_not_taken() -> None:
    """For "total provisions", which has no name in the app, the model wrote profit before tax."""
    step = figure("profit_before_tax", "total provisions", 2024, 2025, company="MOL")
    both = result([line("MOL: Current provisions"), line("MOL: Non-current provisions")])
    question = "What were MOL's total provisions in 2024 and 2025?"
    text = ask(question, both, steps=[step])["answer"].text
    assert "HUF 834,398 million" in text
    assert "before tax" not in text
    without = ask(question, steps=[step])  # no line was picked
    assert kinds(without) == ["narrative"]


@pytest.mark.req("GR-1")
@pytest.mark.parametrize(
    ("name", "asks"),
    [
        ("non_current_assets", "things worth that MOL does not expect to turn into cash"),
        ("receivables", "money had customers not paid yet"),
        ("capital_expenditure", "spend on new plants and equipment"),
        ("total_debt", "gross debt"),
        ("leverage", "how indebted"),
    ],
)
def test_other_words_for_a_line_stay_that_line(name: str, asks: str) -> None:
    name = "net_debt_to_ebitda" if name == "leverage" else name
    state = ask(f"What about MOL, {asks}, 2025?", steps=[figure(name, asks, company="MOL")])
    (step,) = state["plan"].steps
    assert name in write([step])[0]


@pytest.mark.req("TL-6")
@pytest.mark.parametrize(
    ("question", "formula"),
    [
        (
            "MOL's sales in 2025 were how many times those of MVM?",
            result([line("MOL: Net sales"), line("MVM: Sales revenue")]),
        ),
        (
            "MVM's capital expenditure in 2025 was how many times that of 2024?",
            result(
                [
                    line("MVM: Acquisition of property, plant and equipment, intangible assets"),
                    line(
                        "MVM: Acquisition of property, plant and equipment, intangible assets",
                        2024,
                    ),
                ]
            ),
        ),
        (
            "What percentage of MVM's staff costs are its material-type expenses?",
            result([line("MVM: Staff costs"), line("MVM: Material-type expenses")]),
        ),
        (
            "By how much did MOL's inventories exceed its intangible assets?",
            result([line("MOL: Inventories"), line("MOL: Intangible assets")]),
        ),
    ],
)
def test_lines_are_not_added_if_the_question_wants_a_share_or_a_difference(
    question: str, formula: Written
) -> None:
    figures = ask(question, formula)["answer"].figures
    assert not any(isinstance(f, Calculation) for f in figures)
    assert len(figures) == 2, "the two figures are still given"


@pytest.mark.req("TL-6")
def test_money_received_is_not_added_to_money_paid() -> None:
    more = result(
        [
            line("MVM: Dividends, interim dividends paid"),
            line("MVM: Dividends received (in Cash flows from investing activities)"),
        ],
        [line("MVM: Profit after tax")],
    )
    text = ask(
        "The cash that went out of MVM as dividends was more than its profit after tax."
        " How much more?",
        more,
    )["answer"].text
    assert "Your question does not name this line, so check it: Dividends received" in text


PROVISIONS = [
    line(f"MOL: {name}", year)
    for name in ("Current provisions", "Non-current provisions")
    for year in (2024, 2025)
]


@pytest.mark.req("TL-6")
def test_two_years_are_two_sums_unless_they_are_to_be_added() -> None:
    each = ask("What were MOL's total provisions in 2024 and 2025?", result(PROVISIONS))
    assert [figure.year for figure in each["answer"].figures] == [2024, 2025]
    assert "HUF 834,398 million" in each["answer"].text
    both = ask("What were MOL's provisions of 2024 and 2025 taken together?", result(PROVISIONS))
    assert only(both).amount == "HUF 1,659,252 million"


@pytest.mark.req("GR-1")
def test_open_question_about_a_line_still_searches_the_text() -> None:
    steps = [
        figure("inventories", "inventories", company="MOL"),
        search("inventories"),
    ]
    state = ask("what's happening with MOL inventories in 2025", steps=steps)
    assert write(state["plan"].steps) == ["fact MOL inventories 2025", "narrative MOL 2025"]


@pytest.mark.req("GR-1", "TL-6")
def test_part_that_is_no_line_is_searched_for_beside_a_figure() -> None:
    state = ask(
        "Inventories and pledged goods at MOL, 2025",
        result([line("MOL: Inventories")]),
        steps=[CALCULATION | {"asks": "inventories and pledged goods"}],
        missing=["pledged goods"],
    )
    assert write(state["plan"].steps) == ["fact MOL inventories 2025", "narrative MOL 2025"]


@pytest.mark.req("GR-2", "TL-6")
def test_company_without_a_report_is_no_part_to_search_for() -> None:
    """The reports of MOL were searched for "ORLEN", and ORLEN was no longer called not covered."""
    state = ask(
        "How does MOL compare with ORLEN on leverage for 2025?",
        result([line("MOL: net debt")], [line("MOL: EBITDA")]),
        steps=[CALCULATION | {"asks": "leverage"}],
        missing=["ORLEN"],
        others=["ORLEN"],
    )
    assert write(state["plan"].steps) == ["ratio MOL net_debt_to_ebitda 2025"]
    assert state["plan"].not_covered == ["ORLEN"]
