"""What the page says before the first question."""

from collections.abc import Mapping, Sequence

EXAMPLES = (
    ("A figure", "What were MOL's total assets in 2025?"),
    ("A ratio", "What was MVM's net debt to EBITDA in 2025?"),
    ("A comparison", "Compare the operating margin of MOL and MVM in 2025."),
    ("A change and what is behind it", "Which lines made MOL's operating profit fall in 2025?"),
    ("The text of a report", "What does MOL say about its dependence on Russian crude? 2025"),
)
CANNOT = (
    "I cannot answer questions about other companies or years, about quarters, forecasts, share"
    " prices or credit ratings, and I give no advice on investments. I look up and calculate"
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
