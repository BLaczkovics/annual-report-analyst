"""How the parts of an answer are put together."""

from pathlib import Path

import pytest

from analyst.compose import about_figures, about_text, below, plain
from analyst.ratios import Ratio
from analyst.statements import statements
from analyst.store import Store
from analyst.tools import compute_ratio, explain_change, lookup_fact
from analyst.types import (
    Calculation,
    Change,
    Choice,
    Fact,
    Figure,
    Finding,
    Item,
    Passage,
    Reading,
    SearchResult,
)

STORE = Store(Path(__file__).parents[2] / "data" / "analyst.duckdb")


def fact(company: str, item: str, year: int = 2025) -> Figure:
    found = STORE.fact(company, item, year)
    assert found is not None
    return found


def change(company: str, name: Item | Ratio, years: tuple[int, int] = (2024, 2025)) -> Change:
    return explain_change(STORE, company, name, list(years)).changes[0]


def ratio(company: str, name: Ratio, year: int = 2025) -> Figure:
    return compute_ratio(STORE, company, name, [year]).calculations[0]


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
    question = "Is MOL's equity higher than its liabilities?"
    text = figures_text(question, figures, Choice(statements=[said]))
    assert text.startswith(f"Yes. {said}\n\n- MOL's equity in 2025 was HUF")


@pytest.mark.req("UI-1", "GR-4")
@pytest.mark.parametrize(
    ("question", "figures", "said"),
    [
        ("Is MVM's debt higher than its equity?", [ratio("MVM", "debt_to_equity")], "No."),
        ("Does MVM have more equity than debt?", [ratio("MVM", "debt_to_equity")], "Yes."),
        ("Is MOL's leverage above 3x in 2025?", [ratio("MOL", "net_debt_to_ebitda")], "No."),
        ("Is MOL's leverage at most 3x?", [ratio("MOL", "net_debt_to_ebitda")], "Yes."),
        ("Did MOL's revenue grow in 2025?", [change("MOL", "revenue")], "No."),
        ("Did MOL's revenue fall in 2025?", [change("MOL", "revenue")], "Yes."),
        ("Was MOL's revenue lower in 2025 than in 2024?", [change("MOL", "revenue")], "Yes."),
        ("Was MOL's revenue lower in 2024 than in 2025?", [change("MOL", "revenue")], "No."),
        ("Is MOL's cash lower than MVM's?", [fact("MOL", "cash"), fact("MVM", "cash")], "No."),
        ("Does MVM have less cash than MOL?", [fact("MOL", "cash"), fact("MVM", "cash")], "Yes."),
        ("Is MOL's debt to equity ratio below 1?", [ratio("MOL", "debt_to_equity")], "Yes."),
        ("Is MVM's net profit positive?", [fact("MVM", "net_profit")], "Yes."),
        ("Did MVM make a loss in 2025?", [fact("MVM", "net_profit")], "No."),
    ],
)
def test_code_works_out_yes_or_no(question: str, figures: list[Figure], said: str) -> None:
    """The word came from the model: "Yes. MVM's equity was higher than its total debt"."""
    choice = Choice(statements=statements(figures, question)[:1])
    assert figures_text(question, figures, choice).startswith(f"{said} M")


@pytest.mark.parametrize(
    ("question", "figures"),
    [
        ("Did MOL's revenue fall by more than 10% in 2025?", [change("MOL", "revenue")]),
        ("Did MOL's revenue not grow in 2025?", [change("MOL", "revenue")]),
        ("Did MOL's net profit suffer when prices rose?", [change("MOL", "net_profit")]),
        (
            "Is leverage above 0.7x at MOL from 2024 to 2025?",
            [ratio("MOL", "net_debt_to_ebitda", 2024), ratio("MOL", "net_debt_to_ebitda")],
        ),
        (
            "Did revenue and net debt of MOL fall in 2025?",
            [change("MOL", "revenue"), change("MOL", "net_debt")],
        ),
    ],
)
def test_no_yes_or_no_where_code_cannot_tell(question: str, figures: list[Figure]) -> None:
    text = figures_text(question, figures, Choice(statements=statements(figures, question)))
    assert not text.startswith(("Yes", "No", "That is not so"))


@pytest.mark.parametrize(
    "question", ["Which has more cash, MOL or MVM?", "Does MOL or MVM have more cash?"]
)
def test_yes_is_no_answer_to_which(question: str) -> None:
    said = "MOL's cash was higher than MVM's in 2025."
    figures = [fact("MOL", "cash"), fact("MVM", "cash")]
    assert figures_text(question, figures, Choice(statements=[said])).startswith(said)


def test_statement_that_code_did_not_make_is_not_shown() -> None:
    choice = Choice(statements=["MOL is the best company."])
    assert "best" not in figures_text("Is MOL's cash high?", [fact("MOL", "cash")], choice)


@pytest.mark.req("UI-1")
@pytest.mark.parametrize(
    ("question", "item", "said"),
    [
        ("why did mol's operating cash flow fall", "operating_cash_flow", "rose"),
        ("Why did MOL's equity grow in 2025?", "equity", "fell"),
        ("Why did MOL's operating cash flow go down in 2025?", "operating_cash_flow", "rose"),
        ("Why was MOL's operating cash flow lower than in 2024?", "operating_cash_flow", "rose"),
        ("What caused the drop in MOL's operating cash flow?", "operating_cash_flow", "rose"),
        ("Can you explain the fall in operating cash flow?", "operating_cash_flow", "rose"),
        ("Is the fall in operating cash flow due to prices?", "operating_cash_flow", "rose"),
        ("What drove MOL's equity growth in 2025?", "equity", "fell"),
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
        "What was MOL's equity growth in 2025?",
        "Why did MOL's equity not grow in 2025?",
        "Why did MOL's equity stop growing in 2025?",
        "How did MOL's equity develop after the increase in taxes?",
        "How did rising oil prices affect MOL's equity in 2025?",
        "What is MOL doing to increase its equity?",
        "When did MOL's equity grow?",
    ],
)
def test_right_or_open_question_is_not_corrected(question: str) -> None:
    """MOL's equity fell. "That is not so" denied what nobody had said about it."""
    assert "not so" not in figures_text(question, [change("MOL", "equity")])


@pytest.mark.parametrize(
    "question",
    [
        "Which company's net debt grew in 2025?",
        "Did MOL's or MVM's net debt fall in 2025?",
        "Why did MOL's net debt fall in 2025, unlike MVM's?",
    ],
)
def test_two_companies_that_moved_apart_are_not_corrected(question: str) -> None:
    changes: list[Figure] = [change("MOL", "net_debt"), change("MVM", "net_debt")]
    said = "MVM's net debt rose from 2024 to 2025."
    assert "not so" not in figures_text(question, changes, Choice(statements=[said]))


def test_larger_loss_is_not_called_a_wrong_premise() -> None:
    question = "Why did MVM's net finance loss increase in 2025?"
    assert "not so" not in figures_text(question, [change("MVM", "net_finance_result")])


def test_direction_is_said_if_the_figure_itself_does_not_say_it() -> None:
    said = "MOL's net finance result rose from 2024 to 2025."
    figures: list[Figure] = [change("MOL", "net_finance_result")]
    text = figures_text("Did it improve or worsen?", figures, Choice(statements=[said]))
    assert text.startswith(f"{said}\n\nMOL's net finance result changed by HUF +89,312 million")


def test_change_that_rounding_hides_is_none() -> None:
    text = figures_text("How did it change?", [change("MOL", "net_margin")])
    assert text.startswith("MOL's net margin hardly changed, by 0.0 percentage points")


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
@pytest.mark.parametrize(
    ("question", "figures"),
    [
        ("What was MVM's net profit/loss in 2025?", [fact("MVM", "net_profit")]),
        ("MOL's revenue/EBITDA in 2025?", [fact("MOL", "revenue"), ratio("MOL", "ebitda")]),
        ("MOL operating profit/EBIT in 2025", [fact("MOL", "operating_profit")]),
        (
            "MOL net debt and net debt/EBITDA 2025",
            [ratio("MOL", "net_debt"), ratio("MOL", "net_debt_to_ebitda")],
        ),
        (
            "What were MOL's EBIT and leverage in 2025?",
            [fact("MOL", "operating_profit"), ratio("MOL", "net_debt_to_ebitda")],
        ),
        ("What was MOL's profit from operation in 2025?", [fact("MOL", "operating_profit")]),
        ("Why did MOL's net finance expense go up?", [change("MOL", "net_finance_result")]),
        ("MOL's net sales in 2025", [fact("MOL", "revenue")]),
    ],
)
def test_figure_that_is_asked_for_is_not_called_the_closest(
    question: str, figures: list[Figure]
) -> None:
    others = [f.label if isinstance(f, Calculation) else "" for f in figures]
    choice = Choice(other=[*others, "revenue", "operating profit", "net finance result"])
    text = figures_text(question, figures, choice)
    assert "no figure" not in text
    assert "Also looked up" not in text


@pytest.mark.req("GR-6")
@pytest.mark.parametrize(
    ("question", "figure", "quantity"),
    [
        ("MOL FFO to net debt 2025", ratio("MOL", "net_debt"), "FFO to net debt"),
        ("MOL's revenue per employee in 2025?", fact("MOL", "revenue"), "revenue per employee"),
        ("What share of MOL's revenue came from Croatia?", fact("MOL", "revenue"), "share"),
        ("MVM's cash conversion cycle in 2025", fact("MVM", "cash"), "cash conversion cycle"),
    ],
)
def test_part_of_what_is_asked_for_is_not_the_answer(
    question: str, figure: Figure, quantity: str
) -> None:
    choice = Choice(quantity=quantity, other=["revenue", "cash", "net debt"])
    text = figures_text(question, [figure], choice)
    assert text.startswith(f"I have no figure for exactly this: {quantity}. The closest I have:")


@pytest.mark.req("GR-6")
@pytest.mark.parametrize(
    ("question", "name"),
    [
        ("Is MOL's interest cover on EBIT above 20x in 2025?", "ebitda_to_interest_paid"),
        ("Is MOL's net debt / EBIT below 1x in 2025?", "net_debt_to_ebitda"),
    ],
)
def test_statement_about_a_similar_ratio_is_no_answer(question: str, name: Ratio) -> None:
    """ "Yes" stood before the cover on EBITDA, which is 33. The one on EBIT is 13."""
    figures = [ratio("MOL", name)]
    choice = Choice(statements=statements(figures, question))
    assert figures_text(question, figures, choice).startswith("I have no figure for exactly")


@pytest.mark.req("GR-6")
def test_cover_on_ebitda_is_not_called_the_one_on_ebit() -> None:
    cover = compute_ratio(STORE, "MOL", "ebitda_to_interest_paid", [2025]).calculations[0]
    choice = Choice(quantity="interest cover on EBIT")
    text = figures_text("interest cover on EBIT for MOL in 2025", [cover], choice)
    assert text.startswith("I have no figure for exactly this: interest cover on EBIT.")
    assert "no figure" not in figures_text("interest cover of MOL in 2025", [cover], choice)


@pytest.mark.req("TL-6", "UI-1")
@pytest.mark.parametrize(
    "question",
    [
        "average equity of MVM for 2024 and 2025",
        "MVM's equity, average of two years",
        "MVM equity 2024-2025 average",
        "the mean equity of MVM",
        "average MVM equity 2024 to 2025",
        "avg equity of MVM",
    ],
)
def test_average_is_worked_out_from_the_figures_below(question: str) -> None:
    figures = [fact("MVM", "equity", 2024), fact("MVM", "equity")]
    # (2,169,354 + 2,044,070) / 2
    assert figures_text(question, figures).startswith(
        "MVM's average equity was HUF 2,106,712 million, the average of the figures for 2024 and"
        " 2025:\n\n- MVM's equity in 2024 was HUF"
    )
    assert "average" not in figures_text("MVM equity, and average headcount", figures)


@pytest.mark.req("TL-6")
def test_average_of_a_payment_and_of_a_result() -> None:
    years = (2023, 2024, 2025)
    paid = [fact("MOL", "capital_expenditure", year) for year in years]
    amounts = [abs(f.value) for f in paid if isinstance(f, Fact)]
    text = figures_text("MOL's average capex from 2023 to 2025?", paid)
    assert f"HUF {round(sum(amounts) / 3 / 10**6):,} million, the average" in text
    assert "for 2023, 2024 and 2025:" in text
    debt = [ratio("MOL", "net_debt", year) for year in years]
    # (685,605 + 819,394 + 674,824) / 3
    text = figures_text("What was MOL's average net debt from 2023 to 2025?", debt)
    assert text.startswith("MOL's average net debt was HUF 726,608 million,")


@pytest.mark.req("TL-6")
def test_average_is_not_what_the_model_calls_something_else() -> None:
    figures = [fact("MVM", "equity", 2024), fact("MVM", "equity")]
    choice = Choice(quantity="average equity", other=["equity"])
    text = figures_text("average equity of MVM for 2024 and 2025", figures, choice)
    assert text.startswith("MVM's average equity was")


@pytest.mark.req("TL-6")
def test_average_of_a_line_that_changed_its_sign_counts_the_signs() -> None:
    net = [fact("MOL", "Total finance expense, net", year) for year in (2023, 2024, 2025)]
    text = figures_text("MOL's average total finance expense, net from 2023 to 2025?", net)
    # (12,526 - 66,916 + 22,396) / 3, and not the 33,946 of the amounts
    assert "HUF -10,665 million" in text.split("\n")[0]


@pytest.mark.req("TL-6")
def test_average_takes_only_the_years_it_is_asked_for() -> None:
    figures = [fact("MOL", "revenue", year) for year in (2023, 2024, 2025)]
    # (8,908,499 + 9,178,677) / 2
    start = "MOL's average revenue was HUF 9,043,588 million, the average of the figures for 2023"
    question = "What was MOL's average revenue in 2023 and 2024?"
    assert figures_text(question, figures).startswith(f"{start} and 2024:")


@pytest.mark.req("TL-6")
@pytest.mark.parametrize(
    "question",
    [
        "MOL's average revenue in 2023, 2024, and 2025",
        "average revenue per year of MOL from 2023 to 2025",
        "average revenue across 2023, 2024 and 2025 at MOL",
        "What was the average revenue of MOL and MVM from 2023 to 2025?",
        "MOL and MVM's average revenue, 2023 to 2025",
        "MOL's average revenue in FY23, FY24 and FY25",
        "MOL's average revenue in 2023, in 2024 and in 2025",
        "MOL's average revenue in 2023, 2024, and FY25",
        "MOL's average revenue FY23-25",
        "MOL's average revenue in FY2023-FY2025",
        "MOL's average revenue from 2023 up to and including 2025",
        "average revenue MOL 2023-2025",
        "average revenue mol 2023-2025",
        "MOL revenue average 2023 to 2025",
        "MOL revenue, average FY23-25",
        "What average revenue did MOL have from 2023 to 2025?",
        "average revenue generated by MOL from 2023 to 2025",
        "What was MOL's average revenue since 2023, and how many stations did it run?",
    ],
)
def test_average_in_other_plain_words_is_worked_out(question: str) -> None:
    figures = [fact("MOL", "revenue", year) for year in (2023, 2024, 2025)]
    assert figures_text(question, figures).startswith("MOL's average revenue was HUF 8,927,820")


@pytest.mark.req("GR-6")
@pytest.mark.parametrize(
    "question",
    [
        "What was MOL's average revenue in 2025?",
        "What was MOL's average revenue in 2023 and 2024, and what was its revenue in 2025?",
        "What was MOL's revenue in 2025 and its average revenue over 2023 and 2024?",
        "MOL's average revenue in 2023 and 2024 and MVM's average revenue in 2024 and 2025",
        "MOL's average revenue growth 2023-2025",
        "Average revenue of MOL and MVM in 2023 and 2024, and MOL's revenue in 2025",
        "What was the average growth rate of MOL's revenue from 2023 to 2025?",
        "MOL's average annual growth of revenue 2023-2025",
        "MOL's compound annual growth rate of revenue 2023-2025",
    ],
)
def test_average_with_unclear_years_or_of_growth_is_not_worked_out(question: str) -> None:
    text = figures_text(question, [fact("MOL", "revenue", year) for year in (2023, 2024, 2025)])
    assert text.startswith("I do not work out this average.")


@pytest.mark.req("GR-6")
def test_average_without_a_year_in_the_middle_is_not_worked_out() -> None:
    figures = [fact("MOL", "revenue", year) for year in (2023, 2025)]
    question = "What was MOL's average revenue since 2023?"
    assert figures_text(question, figures).startswith("I do not work out this average.")


@pytest.mark.req("TL-6")
def test_average_of_a_balance_in_other_words_is_worked_out() -> None:
    figures = [fact("MOL", "cash", year) for year in (2023, 2024, 2025)]
    # (412,977 + 433,610 + 360,767) / 3
    for asked in ("cash balance from 2023 to 2025", "cash at YE23, YE24 and YE25"):
        text = figures_text(f"What was MOL's average {asked}?", figures)
        assert text.startswith("MOL's average cash was HUF 402,451 million")


@pytest.mark.req("GR-4", "GR-6")
def test_average_of_figures_that_no_sum_checks_is_not_worked_out() -> None:
    shares = [fact("MOL", "earnings_per_share", year) for year in (2023, 2024, 2025)]
    text = figures_text("What was MOL's average EPS from 2023 to 2025?", shares)
    assert "average earnings per share was" not in text


@pytest.mark.req("GR-6")
@pytest.mark.parametrize(
    ("question", "item"),
    [
        ("What were MOL's average dividends per share from 2023 to 2025?", "dividends_paid"),
        ("What was MOL's average sales price from 2023 to 2025?", "revenue"),
        ("MOL's average capex to revenue 2023 to 2025", "capital_expenditure"),
    ],
)
def test_average_of_a_longer_name_is_not_the_one_of_the_line(question: str, item: str) -> None:
    figures = [fact("MOL", item, year) for year in (2023, 2024, 2025)]
    choice = Choice(quantity="", other=["dividends paid", "revenue", "capital expenditure"])
    assert "the average of" not in figures_text(question, figures, choice)


@pytest.mark.req("GR-6")
def test_average_that_is_not_worked_out_is_named_as_missing() -> None:
    leverage = [ratio("MOL", "net_debt_to_ebitda", 2024), ratio("MOL", "net_debt_to_ebitda")]
    question = "MOL's average leverage over 2024 to 2025?"
    assert "I do not work out this average." in figures_text(question, leverage)
    equity = [fact("MVM", "equity", 2024), fact("MVM", "equity")]
    assert "I do not work out this average." in figures_text("MVM's median equity", equity)
    assert "I do not work out this average." in figures_text("MVM's average equity", equity[:1])


@pytest.mark.req("GR-6")
@pytest.mark.parametrize(
    "question",
    [
        "What was MOL's average revenue growth from 2023 to 2025?",
        "MOL's average revenue per employee",
        "How did MOL's average revenue change?",
        "Is MOL's 2025 revenue above the average revenue of 2023 and 2024?",
        "MOL's revenue in 2025 compared with its average revenue",
    ],
)
def test_average_beside_something_else_is_not_worked_out(question: str) -> None:
    figures = [fact("MOL", "revenue", year) for year in (2023, 2024, 2025)]
    assert "'s average revenue was" not in figures_text(question, figures)


@pytest.mark.req("GR-6")
@pytest.mark.parametrize(
    "question",
    [
        "MOL revenue 2025 EUR mn",
        "MOL revenue 2025 €m",
        "What was MOL's revenue in euros in 2025?",
        "MOL revenue 2025 in EUR million",
        "MOL revenue in million US dollars, 2025",
        "MOL's revenue 2025, USD bn",
        "MOL revenue in $",
        "How many euros was MOL's revenue in 2025?",
        "How many million euros was MOL's revenue in 2025?",
        "MOL revenue 2025 EUR",
        "MOL revenue 2025 (EUR)",
        "What was MOL's revenue in U.S. dollars in 2025?",
    ],
)
def test_amount_in_another_currency_is_named_as_missing(question: str) -> None:
    text = figures_text(question, [fact("MOL", "revenue")])
    assert text.startswith("I do not convert currencies. The reports give this in HUF:")


@pytest.mark.req("GR-6")
def test_currency_is_not_named_without_need() -> None:
    revenue = [fact("MOL", "revenue")]
    assert "convert" not in figures_text("MOL's revenue in HUF million, 2025", revenue)
    assert "convert" not in figures_text("What was MOL's revenue in 2025?", revenue)
    assert "convert" not in figures_text("MOL's revenue 2025, given the weaker dollar?", revenue)
    margin = [ratio("MOL", "operating_margin")]
    assert "convert" not in figures_text("MOL's operating margin in euros", margin)


@pytest.mark.req("UI-1", "GR-4")
def test_change_that_does_not_fit_the_rounded_values_is_explained() -> None:
    said = "worked out from the exact values"
    assert said in "".join(below([change("MOL", "return_on_equity", (2023, 2024))])) or said in (
        "".join(below([change("MOL", "return_on_equity")]))
    )
    assert said not in "".join(below([change("MOL", "revenue")]))


@pytest.mark.parametrize(
    "question",
    [
        "What does MVM's equity mean for lenders?",
        "What does MVM mean by equity, and how high was it in 2025?",
        "MVM's average headcount and equity in 2025",
        "Compare MVM's average cost of debt with its equity",
    ],
)
def test_average_of_something_else_is_no_average_of_this(question: str) -> None:
    assert "average" not in figures_text(question, [fact("MVM", "equity")])


def test_average_of_a_ratio_with_one_side_only() -> None:
    question = "average net debt/equity of MOL in 2024 and 2025"
    text = figures_text(question, [ratio("MOL", "net_debt", 2024), ratio("MOL", "net_debt")])
    assert text.startswith("I have no figure for exactly this: net debt/equity.")
    assert "Also looked up" not in text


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
    assert len(text.splitlines()) == 5, "the formula once, two lines for each company"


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
    reading = Reading(stated="no", not_stated="", findings=[])
    assert list(about_text(SEARCH, reading)) == [
        "I found no passage in MOL's reports that answers what you ask about this: stations."
        " The closest: MOL annual report 2025, PDF page 27."
    ]


def test_part_of_an_answer_is_called_a_part() -> None:
    reading = Reading(stated="partly", not_stated="the countries.", findings=[FINDING])
    *_, last = about_text(SEARCH, reading)
    assert last == "These passages answer only a part of this: stations."


def test_nothing_is_called_a_part_if_nothing_is_shown() -> None:
    reading = Reading(stated="partly", not_stated="the countries.", findings=[])
    assert list(about_text(SEARCH, reading)) == []


def test_signs_in_a_report_do_not_change_the_page() -> None:
    assert plain("a *b* $5 and $6\n# c") == "a \\*b\\* \\$5 and \\$6 \\# c"


@pytest.mark.req("UI-1")
def test_many_figures_are_a_table() -> None:
    figures: list[Figure] = [
        figure
        for company in ("MOL", "MVM")
        for figure in lookup_fact(STORE, company, "total_assets", [2023, 2024, 2025]).facts
    ]
    text = figures_text("Total assets of MOL and MVM since 2023", figures)
    head, _, mol, mvm, *below = text.splitlines()
    assert head == "| Company | Figure | 2023 | 2024 | 2025 |"
    assert mol == "| MOL | total assets, HUF million | 7,703,125 | 8,474,001 | 8,193,438 |"
    assert "| 7,025,452 | 5,704,646 (restated, first published as 5,975,709) | 5,717,106 |" in mvm
    assert below == [
        "",
        "Sources:",
        "",
        "- MOL, total assets: MOL annual report 2024, PDF page 53 (2023);"
        " MOL annual report 2025, PDF page 199 (2024, 2025)",
        "- MVM, total assets: MVM annual report 2024, PDF page 8 (2023);"
        " MVM annual report 2025, PDF page 8 (2024, 2025)",
    ]


@pytest.mark.req("UI-1")
def test_lines_from_the_same_pages_share_a_source() -> None:
    items: tuple[Item, ...] = ("total_assets", "equity", "cash", "inventories", "payables")
    text = figures_text("", [fact("MVM", item) for item in items])
    assert text.endswith(
        "- MVM, total assets, cash (printed as Cash and cash equivalents), inventories:"
        " MVM annual report 2025, PDF page 8\n"
        "- MVM, equity, payables (printed as Trade payables and other non-derivative financial"
        " liabilities): MVM annual report 2025, PDF page 9"
    )


@pytest.mark.req("UI-1")
def test_table_has_ratios_with_their_own_unit() -> None:
    names: tuple[Ratio, ...] = ("operating_margin", "current_ratio", "net_debt")
    text = figures_text("", [ratio(company, name) for company in ("MOL", "MVM") for name in names])
    assert "| MOL | operating margin | 5." in text
    assert "| MOL | net debt, HUF million | " in text
    assert text.count("| Company |") == 1


@pytest.mark.req("UI-1")
def test_many_changes_are_a_table_too() -> None:
    """Two companies in three years, which were five long sentences."""
    figures = [
        change
        for company in ("MOL", "MVM")
        for change in explain_change(STORE, company, "total_assets", [2023, 2024, 2025]).changes
    ]
    assert len(figures) == 5
    text = figures_text("", [*figures])
    values, changes, _, below = text.split("\n\n")
    assert values.splitlines()[::2] == [
        "| Company | Figure | 2023 | 2024 | 2025 |",
        "| MOL | total assets, HUF million | 7,703,125 | 8,474,001 | 8,193,438 |",
    ]
    assert values.splitlines()[3] == (
        "| MVM | total assets, HUF million | 7,025,452"
        " | 5,704,646 (restated, first published as 5,975,709) | 5,717,106 |"
    )
    assert changes.splitlines()[::2] == [
        "| Company | Change in | 2023 to 2024 | 2023 to 2025 | 2024 to 2025 |",
        "| MOL | total assets, HUF million"
        " | +770,876 (+10.0%) | +490,313 (+6.4%) | -280,563 (-3.3%) |",
    ]
    assert changes.splitlines()[3] == (
        "| MVM | total assets, HUF million"
        " | -1,049,743 (-14.9%), to 5,975,709 |  | +12,460 (+0.2%) |"
    )
    assert below.splitlines()[-1] == (
        "- MVM, total assets: MVM annual report 2024, PDF page 8 (2023, 2024 as first published);"
        " MVM annual report 2025, PDF page 8 (2024, 2025)"
    )


@pytest.mark.req("UI-1")
def test_changes_of_ratios_and_payments_keep_their_unit_and_direction_in_a_table() -> None:
    names: tuple[Item | Ratio, ...] = ("operating_margin", "current_ratio", "dividends_paid")
    figures: list[Figure] = [change("MOL", name) for name in names]
    figures += [fact("MOL", "equity"), fact("MOL", "cash")]
    text = figures_text("", figures)
    assert "| -1.4 percentage points |" in text
    assert "| MOL | dividends paid, HUF million | (194,982) | (215,057) |" in text
    assert "| MOL | dividends paid, HUF million | +20,075 (+10.3%) |" in text
    assert text.count("| MOL | equity, HUF million |") == 1, "no empty row among the changes"


@pytest.mark.req("UI-1")
def test_table_names_the_source_of_a_ratio_on_the_figures_first_published() -> None:
    calculations = compute_ratio(STORE, "MVM", "current_ratio", [2023, 2024, 2025]).calculations
    figures: list[Figure] = [*calculations, fact("MVM", "equity"), fact("MVM", "cash")]
    assert (
        "- MVM, current ratio: MVM annual report 2024, PDF pages 8 and 9 (2023, 2024 as first"
        " published); MVM annual report 2025, PDF pages 8 and 9 (2024, 2025)"
    ) in figures_text("", figures)


@pytest.mark.req("UI-1")
def test_many_figures_that_may_not_be_meant_are_a_table() -> None:
    items: tuple[Item, ...] = ("total_assets", "equity", "cash", "inventories", "payables")
    figures = [fact("MOL", "revenue"), *(fact("MOL", item) for item in items)]
    names = ["total assets", "equity", "cash", "inventories", "payables"]
    text = figures_text("MOL revenue 2025", figures, Choice(statements=[], other=names))
    assert text.count("\n| MOL |") == 5
    assert text.startswith("MOL's revenue")


@pytest.mark.req("UI-1")
def test_unchecked_figure_is_marked_in_the_table() -> None:
    figures = [fact("MOL", "earnings_per_share", year) for year in (2023, 2024, 2025)]
    figures += [fact("MVM", "revenue", year) for year in (2023, 2024, 2025)]
    text = figures_text("", figures)
    assert "earnings per share, HUF |" in text
    assert text.count("(no sum checks this figure)") == 3


@pytest.mark.req("UI-1")
def test_few_figures_stay_sentences() -> None:
    figures = [fact("MOL", "inventories", year) for year in (2023, 2024, 2025)]
    assert "| Company |" not in figures_text("", figures)


@pytest.mark.req("UI-1")
@pytest.mark.parametrize(("said", "shown"), [(1, True), (3, False)])
def test_a_table_has_no_long_list_of_movements_above_it(said: int, shown: bool) -> None:
    figures = [fact("MOL", "inventories", year) for year in (2023, 2024, 2025)]
    figures += [fact("MOL", "cash", year) for year in (2023, 2024, 2025)]
    chosen = statements(figures)[:said]
    text = figures_text("", figures, Choice(statements=chosen))
    assert (chosen[0] in text) == shown
    assert "| MOL | cash, HUF million |" in text


@pytest.mark.req("UI-1", "GR-4")
def test_comparison_that_answers_the_question_stays_above_a_table_of_changes() -> None:
    names: tuple[Ratio, ...] = ("operating_margin", "net_margin", "ebitda_margin")
    figures: list[Figure] = [change(company, name) for company in ("MOL", "MVM") for name in names]
    possible = statements(figures)
    compared = [text for text in possible if " higher than " in text and "2025" in text][:3]
    movements = [text for text in possible if text.endswith("from 2024 to 2025.")][:3]
    assert len(compared) == len(movements) == 3
    text = figures_text("", figures, Choice(statements=[*compared, *movements]))
    assert text.startswith(" ".join(compared) + "\n\n| Company |")
    assert not any(movement in text for movement in movements), "the table shows them"


@pytest.mark.req("UI-1")
def test_change_that_rounds_to_nothing_has_no_sign() -> None:
    changes = explain_change(STORE, "MOL", "quick_ratio", [2023, 2024, 2025]).changes
    figures: list[Figure] = [*changes, fact("MOL", "equity"), fact("MOL", "cash")]
    assert "| MOL | quick ratio | 0.00 | 0.00 | " in figures_text("", figures)
