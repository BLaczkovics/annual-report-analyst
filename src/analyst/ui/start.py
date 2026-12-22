"""What the page says before the first question."""

from collections.abc import Mapping, Sequence

EXAMPLES = (
    ("A figure", "What were MOL's total assets in 2025?"),
    ("A ratio", "What was MVM's net debt to EBITDA in 2025?"),
    ("A comparison", "Compare the operating margin of MOL and MVM in 2025."),
    ("A change and what is behind it", "Which lines made MOL's operating profit fall in 2025?"),
    ("The text of a report", "What does MOL say about its dependence on Russian crude? 2025"),
)
# Recorded answers in which the agent decides something, each one checked against the reports. Only
# replay mode offers them: the label tells what happened, and a model may take another way.
DECISIONS = (
    ("A yes or no", "Is MVM's debt higher than its equity in 2025?"),
    ("A restated figure", "Total assets, equity and cash of MOL and MVM since 2023"),
    ("A second search", "Does MOL own aircraft? And what was its cash in 2025?"),
    ("A corrected draft", "What does MVM say about its number of employees in 2025?"),
    ("Another company", "Cash of MOL and OMV in 2025"),
    ("A wish for advice", "Should I buy MOL shares?"),
)
# The questions of the evaluation, all of them: also those with a weak answer.
EVALUATION = (
    "MOL net debt end 2025?",
    "When does MVM's debt fall due? Maturity table as at end 2025",
    "MOL 2025 capex, sustaining vs growth",
    "Cash and undrawn committed facilities at MVM, Dec 2025",
    (
        "Extra taxes MOL paid in 2025 because of government measures (windfall tax, Urals-Brent"
        " levy, whatever they call it), and where they are in the P&L"
    ),
    "Net debt / EBITDA for MOL and MVM, both years, same definition for both please",
    "Interest cover MOL 2025, EBITDA based",
    "Operating cash flow before working capital, MOL vs MVM, 2024 and 2025",
    "How much of MVM's revenue is regulated and how much is market based? 2025",
    "Compare the share of floating-rate debt at MOL and MVM at end 2025, after swaps",
    (
        "Did either auditor qualify the opinion on MOL or MVM for 2024 or 2025? Any emphasis of"
        " matter?"
    ),
    (
        "Why did MOL's downstream result come out the way it did in 2025? I care about margins "
        "vs volumes vs outages"
    ),
    "what's going on with MVM working capital in 2025",
    "Does the Hungarian state guarantee any of MVM's borrowings?",
    (
        "What drove MVM's EBITDA in 2025 versus 2024? Split by segment if you can, and tell me "
        "what management says versus what the numbers show."
    ),
    (
        "How does the state compensate MVM for selling energy to households at regulated "
        "prices, and how much was booked in 2024 and 2025?"
    ),
    "Is MOL's reported EBITDA for 2025 the same thing as its clean CCS EBITDA? Show me the bridge",
    "Where are MOL's bonds trading now vs the Hungarian sovereign?",
    "What does MVM pay for its long-term Russian gas and what is the price formula?",
    "How close is MVM to its financial covenants, and what are the exact levels?",
)
# What replay mode can answer.
RECORDED = (*(question for _, question in (*EXAMPLES, *DECISIONS)), *EVALUATION)
_APOSTROPHES = str.maketrans(dict.fromkeys("\u2018\u2019\u02bc\u00b4`", "'"))
CANNOT = (
    "I cannot answer questions about other companies or years, about parts of a year, forecasts,"
    " share prices or credit ratings, and I give no advice on investments. I look up and calculate"
    " figures of the balance sheet, the income statement and the cash flow statement. What stands"
    " only in the notes or in the commentary, I search for and quote."
)


def coverage(reports: Mapping[str, Sequence[int]], figures: Mapping[str, Sequence[int]]) -> str:
    """A table of the companies and years. It comes from the data, so a new report is in it."""
    lines = ["| Company | Figures for | Text of the reports for |", "|---|---|---|"]
    for company, years in reports.items():
        texts = (", ".join(map(str, found)) for found in (figures[company], years))
        lines.append(f"| {company} | {' | '.join(texts)} |")
    return "\n".join(lines)


def _bare(question: str) -> str:
    """The question without what only the hand decides: case, spaces, marks at the end."""
    words = question.translate(_APOSTROPHES).casefold().split()
    return " ".join(words).rstrip("?!. ")


_BARE = {_bare(question): question for question in RECORDED}


def as_recorded(question: str) -> str:
    """The recorded wording of a question, or the question itself if it is not a recorded one.

    Every word has to be the same. A similar question may be about another company or year.
    """
    return _BARE.get(_bare(question), question)
