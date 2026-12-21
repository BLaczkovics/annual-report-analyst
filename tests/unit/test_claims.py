"""Yes, no and "that is not so" are only said for questions that code understands completely."""

from pathlib import Path

import pytest

from analyst.claims import is_named
from analyst.compose import about_figures
from analyst.ratios import RATIOS, Ratio, words
from analyst.statements import replies, statements
from analyst.store import Store
from analyst.tools import compute_ratio, explain_change
from analyst.types import Calculation, Change, Choice, Fact, Figure, Item

STORE = Store(Path(__file__).parents[2] / "data" / "analyst.duckdb")


def fact(company: str, item: Item, year: int = 2025) -> Fact:
    found = STORE.fact(company, item, year)
    assert found is not None
    return found


def ratio(company: str, name: Ratio, year: int = 2025) -> Calculation:
    return compute_ratio(STORE, company, name, [year]).calculations[0]


def change(company: str, name: Item | Ratio, first: int = 2024) -> Change:
    return explain_change(STORE, company, name, [first, 2025]).changes[0]


def word(question: str, *figures: Figure) -> str:
    """The yes or no that the answer can begin with."""
    found = {reply for reply in replies(figures, question).values() if reply}
    return found.pop() if len(found) == 1 else ""


@pytest.mark.req("UI-1")
@pytest.mark.parametrize(
    ("question", "figure", "said"),
    [
        ("Did MOL's revenue go up in 2025?", change("MOL", "revenue"), "No"),
        ("is mol's leverage up?", change("MOL", "net_debt_to_ebitda"), "No"),
        ("Has MOL's leverage gone down?", change("MOL", "net_debt_to_ebitda"), "Yes"),
        ("Is the revenue of MOL falling?", change("MOL", "revenue"), "Yes"),
        ("Was there a fall in MVM's revenue in 2025?", change("MVM", "revenue"), "Yes"),
        ("Did MVM's long-term debt rise in 2025?", change("MVM", "long_term_debt"), "Yes"),
        ("Did MOL's revenue fall from 2024 to 2025?", change("MOL", "revenue"), "Yes"),
        ("Was MOL's EBITDA higher than the year before?", change("MOL", "ebitda"), "No"),
        ("Is MOL's leverage no more than 1x?", ratio("MOL", "net_debt_to_ebitda"), "Yes"),
        ("Is MVM's current ratio no lower than 1?", ratio("MVM", "current_ratio"), "Yes"),
        ("Does MVM have an operating margin above 20%?", ratio("MVM", "operating_margin"), "No"),
        ("Was MVM's free cash flow negative in 2025?", ratio("MVM", "free_cash_flow"), "No"),
        ("Was MVM profitable in 2025?", fact("MVM", "net_profit"), "Yes"),
    ],
)
def test_plain_questions_get_a_word(question: str, figure: Figure, said: str) -> None:
    assert word(question, figure) == said


def test_two_figures_are_compared_in_the_order_of_the_question() -> None:
    cash = fact("MOL", "cash"), fact("MVM", "cash")
    assert word("Does MOL have more cash than MVM at the end of 2025?", *cash) == "Yes"
    assert word("Was the cash of MVM higher than that of MOL?", *cash) == "No"
    margins = ratio("MOL", "equity_ratio"), ratio("MVM", "equity_ratio")
    assert word("Did MVM have a higher equity ratio than MOL at year-end 2025?", *margins) == "No"
    lines = fact("MOL", "equity"), fact("MOL", "total_liabilities")
    assert word("Does MOL's equity exceed its liabilities?", *lines) == "Yes"
    assert word("Is MOL's equity higher than its total liabilities? 2025", *lines) == "Yes"
    more = *cash, fact("MOL", "equity"), fact("MVM", "equity")
    found = replies(more, "Is MOL's cash higher than MVM's?")
    assert [text for text, reply in found.items() if reply] == [
        "MOL's cash was higher than MVM's in 2025."
    ]


def test_both_ends_of_a_period_are_taken_from_the_question() -> None:
    """The steps in between can go the other way."""
    question = "Did MOL's revenue go up from 2023 to 2025?"
    assert word(question, *(fact("MOL", "revenue", year) for year in (2023, 2024, 2025))) == "No"


@pytest.mark.req("GR-6")
@pytest.mark.parametrize(
    "question",
    [
        "Did MOL's revenue fall more than MVM's in 2025?",
        "Did MOL's revenue fall faster than MVM's?",
        "Did MOL's revenue fall more than 10% in 2025?",
        "Did MOL's revenue drop 10% in 2025?",
        "Did MOL's revenue fall below HUF 8,000 billion in 2025?",
        "Was MOL's revenue growth negative in 2025?",
        "Is MOL's revenue growth below 5%?",
        "Did MOL's revenue decline slow down in 2025?",
        "Was MOL's revenue higher than the guidance for the year?",
        "Was MOL's revenue lower in 2025 than in 2023?",
        "Did MOL's revenue rise in 2024?",
        "MOL's revenue fell in 2025. Is that bad?",
        "Did MOL's revenue fall for the second year in a row?",
        "Did MOL's revenue fall because of lower oil prices?",
        "Did MOL's revenue fall as a result of lower oil prices?",
        "Is it wrong that MOL's revenue grew in 2025?",
        "Did MOL's revenue and equity fall in 2025?",
        "Can you tell me MOL's revenue growth in 2025?",
        "Is MOL's revenue not falling?",
    ],
)
def test_no_word_on_another_question_about_a_move(question: str) -> None:
    """ "Yes. MOL's revenue fell" stood under "Did it fall more than MVM's?". It did not."""
    assert word(question, change("MOL", "revenue"), change("MVM", "revenue")) == ""
    assert word(question, change("MOL", "revenue")) == ""


@pytest.mark.req("GR-6")
@pytest.mark.parametrize(
    ("question", "figures"),
    [
        ("Is MOL's equity more than three times MVM's?", ("equity",)),
        ("Does MOL have more than twice as much equity as MVM?", ("equity",)),
        ("Is MOL's equity more than 50% higher than MVM's?", ("equity",)),
        ("Is MOL's equity more than half of MVM's?", ("equity",)),
        ("Is MOL's revenue per employee higher than MVM's?", ("revenue",)),
        ("Is MOL's cost of equity lower than MVM's?", ("equity",)),
        ("Is MOL's equity higher than OMV's?", ("equity",)),
        ("Is MOL more indebted than MVM?", ("equity",)),
        ("Is MOL's equity not higher than MVM's?", ("equity",)),
        ("Is MOL's investing cash flow higher than MVM's?", ("investing_cash_flow",)),
    ],
)
def test_no_word_on_another_comparison(question: str, figures: tuple[Item, ...]) -> None:
    pair = [fact(company, item) for item in figures for company in ("MOL", "MVM")]
    assert word(question, *pair) == ""


@pytest.mark.parametrize(
    ("question", "figure"),
    [
        ("Is MVM's equity more than twice its debt?", ratio("MVM", "debt_to_equity")),
        ("Is MVM's debt more than half its equity?", ratio("MVM", "debt_to_equity")),
        ("Is MVM's net debt higher than its equity?", ratio("MVM", "debt_to_equity")),
        ("Has MOL's leverage improved over 2 years?", ratio("MOL", "net_debt_to_ebitda")),
        ("Is MOL's leverage no longer above 0.7x?", ratio("MOL", "net_debt_to_ebitda")),
        ("Is MOL's leverage above 0.63?", ratio("MOL", "net_debt_to_ebitda")),
        ("Did MVM's net finance loss shrink in 2025?", change("MVM", "net_finance_result")),
        ("Is MVM's net finance loss smaller than in 2024?", change("MVM", "net_finance_result")),
        ("Did the loss of Russian crude hurt MOL's net profit?", fact("MOL", "net_profit")),
        ("Did prices have a negative effect on MOL's EBITDA?", ratio("MOL", "ebitda")),
        ("Is MVM's net profit not positive?", fact("MVM", "net_profit")),
        ("Did MOL make a loss on hedges in 2025?", fact("MOL", "net_profit")),
        ("Does a lower debt mean higher leverage?", ratio("MOL", "net_debt_to_ebitda")),
    ],
)
def test_no_word_on_something_else_about_one_figure(question: str, figure: Figure) -> None:
    assert word(question, figure) == ""


def lead(question: str, *figures: Figure) -> str:
    return next(iter(about_figures(question, figures, [], None)))


@pytest.mark.req("UI-1")
@pytest.mark.parametrize(
    "question",
    [
        "why did mol's operating cash flow fall",
        "Why did MOL's operating cash flow fall in 2025 and what follows from it?",
        "Why did the operating cash flow of MOL fall sharply?",
        "Why has MOL's operating cash flow been falling?",
        "Why was MOL's operating cash flow lower in 2025 than in 2024?",
        "Why is MOL's operating cash flow down?",
        "What is behind the drop in MOL's operating cash flow in 2025?",
        "What are the reasons for the decline in MOL's operating cash flow?",
        "What explains the reduction of MOL's operating cash-flow?",
        "How much did MOL's operating cash flow fall in 2025?",
    ],
)
def test_wrong_premise_in_usual_words_is_corrected(question: str) -> None:
    said = "That is not so: MOL's operating cash flow rose from 2024 to 2025."
    assert lead(question, change("MOL", "operating_cash_flow")) == said


@pytest.mark.req("UI-1")
@pytest.mark.parametrize(
    ("question", "line"),
    [
        ("Why did MOL's revenue growth end in 2025?", "revenue"),
        ("Why did MOL's revenue growth turn negative in 2025?", "revenue"),
        ("Why did MOL's growth in revenue end in 2025?", "revenue"),
        ("Why has MOL's equity growth come to an end in 2025?", "equity"),
        ("Why did MOL's operating cash flow fall short of expectations?", "operating_cash_flow"),
        ("What could cause a decline in MOL's operating cash flow?", "operating_cash_flow"),
        ("Explain what a fall in MOL's operating cash flow would mean", "operating_cash_flow"),
        ("Explain what would make MOL's equity rise", "equity"),
        ("Why does MOL want its operating cash flow to fall?", "operating_cash_flow"),
        ("Why did MOL expect a fall in operating cash flow?", "operating_cash_flow"),
        ("Why did MOL's operating cash flow fall in 2023?", "operating_cash_flow"),
        ("Why did MOL's operating cash flow rise in 2024 and fall in 2025?", "revenue"),
        ("What explains the increase in MOL's EBITDA margin in 2025?", "ebitda"),
        ("Why did MOL's net debt to EBITDA rise in 2025?", "ebitda"),
        ("What are the reasons for the rise in MOL's equity ratio?", "equity"),
    ],
)
def test_nothing_is_corrected_that_was_not_said(question: str, line: Item | Ratio) -> None:
    assert "not so" not in lead(question, change("MOL", line))


@pytest.mark.req("GR-6")
@pytest.mark.parametrize(
    ("question", "item"),
    [
        ("Does that mean MOL's equity is low?", "equity"),
        ("What does it mean if MOL's equity falls?", "equity"),
        ("How did the average Brent price affect MOL's revenue in 2025?", "revenue"),
        ("What do average refinery margins say about MOL's revenue?", "revenue"),
        ("What were MOL's sales/revenues in 2025?", "revenue"),
        ("What was MOL's capex/investment in 2025?", "capital_expenditure"),
        ("MVM's net profit/profit after tax in 2025", "net_profit"),
        ("MVM's depreciation/amortisation 2025", "depreciation"),
        ("MVM EBIT/operating result 2025", "operating_profit"),
    ],
)
def test_figure_that_is_there_is_not_called_missing(question: str, item: Item) -> None:
    text = lead(question, fact("MOL", item))
    assert "no figure" not in text
    assert "average" not in text


@pytest.mark.parametrize(
    ("used", "name"),
    [
        ("non-current assets", "non_current_assets"),
        ("pre-tax profit", "profit_before_tax"),
        ("EPS", "earnings_per_share"),
        ("dividends", "dividends_paid"),
        ("PP&E", "property_plant_equipment"),
    ],
)
def test_usual_names_of_lines_are_known(used: str, name: Item) -> None:
    assert is_named(f"What was MOL's {used} in 2025?", fact("MOL", name))


@pytest.mark.parametrize(
    ("used", "name"),
    [("ROE", "return_on_equity"), ("tax rate", "effective_tax_rate"), ("FCF", "free_cash_flow")],
)
def test_usual_names_of_ratios_are_known(used: str, name: Ratio) -> None:
    assert name in RATIOS
    assert is_named(f"What was MOL's {used} in 2025?", ratio("MOL", name)), words(name)


def test_only_what_belongs_together_is_compared() -> None:
    equity, liabilities = fact("MOL", "equity"), fact("MVM", "total_liabilities")
    asked = "Is MOL's equity higher than its liabilities?"
    assert statements([fact("MOL", "cash"), fact("MVM", "equity")]) == []
    assert statements([equity, liabilities], asked) == []
    before = fact("MOL", "equity", 2024)
    assert statements([before, fact("MOL", "total_liabilities")], asked) == []


def test_company_with_the_smaller_loss_has_the_higher_profit() -> None:
    small, large = (
        fact(company, "net_profit").model_copy(update={"value": value})
        for company, value in (("MVM", -3), ("MOL", -5))
    )
    assert "MVM's net profit was higher than MOL's in 2025." in statements([large, small])


def test_amount_and_outflow_are_not_both_called_outflow() -> None:
    lines = [fact("MOL", "cash"), fact("MOL", "investing_cash_flow")]
    said = "MOL's cash was higher than its investing cash flow in 2025."
    assert statements(lines, "Is it higher?") == [said]


@pytest.mark.parametrize(("value", "said"), [("1.1", "higher than"), ("1", "the same as")])
def test_sides_of_a_ratio_near_one(value: str, said: str) -> None:
    near = ratio("MOL", "current_ratio").model_copy(update={"value": type(CURRENT.value)(value)})
    assert statements([near], "Is it higher?") == [
        f"MOL's current assets were {said} its current liabilities in 2025."
    ]


CURRENT = ratio("MOL", "current_ratio")


def test_statement_is_not_shown_beside_a_similar_figure() -> None:
    question = "Is MOL's net debt / EBIT below 1x in 2025?"
    figures = [ratio("MOL", "net_debt_to_ebitda")]
    choice = Choice(statements=statements(figures, question))
    assert "below 1" not in "\n".join(about_figures(question, figures, [], choice))


@pytest.mark.req("GR-6")
@pytest.mark.parametrize(
    "question",
    [
        "Did MVM's net finance cost rise in 2025?",
        "Did MVM's net finance expense fall in 2025?",
        "Was MVM's net finance expense lower in 2025 than in 2024?",
        "Is MVM's net finance cost up over 2024?",
    ],
)
def test_a_cost_is_not_answered_with_the_direction_of_a_result(question: str) -> None:
    """The result fell because the cost rose. "Yes" to "did the cost fall?" was the opposite."""
    assert word(question, change("MVM", "net_finance_result")) == ""


def test_a_cost_is_not_compared_or_denied_as_a_result() -> None:
    pair = ratio("MVM", "net_finance_result"), ratio("MOL", "net_finance_result")
    assert word("Was MVM's net finance cost higher than MOL's in 2025?", *pair) == ""
    assert word("Is MVM's net finance cost positive?", pair[0]) == ""
    asked = "Why did MVM's net finance cost rise in 2025?"
    assert "not so" not in lead(asked, change("MVM", "net_finance_result"))
    assert is_named(asked, change("MVM", "net_finance_result"))


@pytest.mark.req("GR-6")
@pytest.mark.parametrize(
    ("question", "figure"),
    [
        ("Did MVM's operating cash flow fall in 2024 and 2025?", "operating_cash_flow"),
        ("Did MVM's cash fall during 2024 and 2025?", "cash"),
        ("Was there a fall in MOL's revenue in 2024 and 2025?", "revenue"),
        ("Is MOL's net debt up over 2024?", "net_debt"),
        ("Is MOL's revenue down over 2025?", "revenue"),
    ],
)
def test_no_word_if_the_years_can_be_read_in_two_ways(question: str, figure: Item | Ratio) -> None:
    """It rose in 2024 and fell in 2025, so "in 2024 and 2025" is not "from 2024 to 2025"."""
    company = "MVM" if "MVM" in question else "MOL"
    assert word(question, change(company, figure), change(company, figure, 2023)) == ""


def test_between_two_years_is_one_change() -> None:
    asked = "Did MOL's revenue fall between 2024 and 2025?"
    assert word(asked, change("MOL", "revenue")) == "Yes"


@pytest.mark.req("UI-1")
@pytest.mark.parametrize(
    ("question", "company", "line"),
    [
        ("Why did MVM's free cash flow rise in 2025, compared with 2023?", "MVM", "free_cash_flow"),
        ("Why did MOL's equity rise in 2025, against 2023?", "MOL", "equity"),
        ("Why did MOL's equity grow in 2025, as a share of total assets?", "MOL", "equity"),
        ("Why did MOL's receivables grow, in days of sales?", "MOL", "receivables"),
        ("Why did MOL's EBITDA rise in 2025, on a clean CCS basis?", "MOL", "ebitda"),
        ("Why did MOL's revenue rise in 2025, in dollar terms?", "MOL", "revenue"),
        ("Why did MOL's revenue rise, or did it fall?", "MOL", "revenue"),
        ("How much did MOL's revenue rise, or fall, in 2025?", "MOL", "revenue"),
        ("How much did MOL's revenue grow, if at all?", "MOL", "revenue"),
        ("What drove the increase in MOL's net profit in 2025, if any?", "MOL", "net_profit"),
        ("Why did MOL's revenue rise in 2025? I thought it fell.", "MOL", "revenue"),
        ("Why did MOL's revenue rise and equity fall in 2025?", "MOL", "revenue"),
        ("Why did MOL's revenue rise despite the fall in 2025?", "MOL", "revenue"),
    ],
)
def test_nothing_is_corrected_if_the_question_goes_on(
    question: str, company: str, line: Item | Ratio
) -> None:
    """What follows can name another year or quantity, or take the claim back."""
    assert "not so" not in lead(question, change(company, line))


@pytest.mark.parametrize(
    "question",
    [
        "What happened to revenue at MOL?",
        "What contributed to revenue at MOL?",
        "MOL revenue by year",
    ],
)
def test_line_after_an_ordinary_to_or_by_is_named(question: str) -> None:
    assert is_named(question, fact("MOL", "revenue"))
    assert not is_named("MOL's debt to equity", fact("MOL", "equity"))
