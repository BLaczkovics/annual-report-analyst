"""Draws the parts of an answer."""

from collections.abc import Sequence
from itertools import groupby
from pathlib import Path
from typing import Any

import streamlit as st

from analyst.cite import behind, inputs, source
from analyst.compose import plain
from analyst.pictures import cited
from analyst.statements import name
from analyst.types import (
    Answer,
    Calculation,
    Change,
    Fact,
    Figure,
    Finding,
    Passage,
    SearchResult,
    money,
)
from analyst.ui.describe import check_line
from analyst.ui.preview import preview
from analyst.workbook import workbook

PREVIEW = 300  # characters of a passage
KEPT = 100  # pictures for all visitors together, each 0.2 to 0.4 MB


def show_fact(fact: Fact) -> None:
    lines = [
        f"**{plain(fact.label)}, {fact.year}: {fact.amount}**  ",
        f"**Source:** [{fact.report}, PDF page {fact.page_pdf}]({fact.link}),"
        f" printed page {fact.page_printed}  ",
        f"**Status:** {fact.status}, read with {fact.parser}",
    ]
    st.markdown("\n".join(lines))
    if fact.checks:
        st.markdown("\n".join(check_line(check) for check in fact.checks))


def show_figures(figures: Sequence[Figure], pages: Path) -> None:
    """One box for each line or ratio of a company, with all its years. A change has its own."""
    groups: dict[object, list[Figure]] = {}
    for figure in figures:
        line = (figure.company, name(figure), isinstance(figure, Change))
        groups.setdefault(line, []).append(figure)
    for found in groups.values():
        with st.expander(plain(_title(found))):
            _show_group(found)
            facts = sorted(behind(found), key=_page)
            for (report, page), same in groupby(facts, key=_page):
                if image := picture(pages, list(same)):
                    st.image(image, caption=f"{report}, PDF page {page}")


def picture(pages: Path, facts: Sequence[Fact]) -> bytes | None:
    """The page is built anew after every question, with the pictures of all earlier answers."""
    return _drawn(str(pages), tuple(fact.id for fact in facts), facts)


@st.cache_data(max_entries=KEPT, show_spinner=False)
def _drawn(pages: str, marked: tuple[str, ...], _facts: Sequence[Fact]) -> bytes | None:
    """Kept by what is marked: Streamlit does not look at a parameter with a line in front."""
    return cited(Path(pages), _facts)


def _title(figures: Sequence[Figure]) -> str:
    first = figures[0]
    if len(figures) == 1:
        return f"{first.label}, {first.company}, {first.year}: {first.amount}"
    label = f"Change in {first.new.label}" if isinstance(first, Change) else first.label
    return f"{label}, {first.company}: {', '.join(str(figure.year) for figure in figures)}"


def _show_group(figures: Sequence[Figure]) -> None:
    """The results with their formula and lines, then every printed figure behind them once."""
    ratios = [end for figure in figures for end in _ends(figure) if isinstance(end, Calculation)]
    if ratios:
        st.markdown(f"**Formula:** {ratios[0].formula}")
    for figure in figures:
        if not isinstance(figure, Fact):
            st.markdown(f"**{plain(figure.label)}, {figure.year}: {figure.amount}**")
        if isinstance(figure, Change) and figure.parts:
            st.markdown(lines(figure))
    shown = behind(fact for figure in figures for fact in inputs(figure))
    for fact in shown:
        show_fact(fact)
    for first in dict.fromkeys(ratio.original for ratio in ratios if ratio.original):
        where = source(first.inputs)
        st.markdown(f"**{first.year} on the figures first published: {first.amount}** ({where})")
        for fact in first.inputs:
            if fact.id not in {one.id for one in shown}:
                show_fact(fact)


def _ends(figure: Figure) -> tuple[Fact | Calculation, ...]:
    return (figure.old, figure.new) if isinstance(figure, Change) else (figure,)


def lines(change: Change) -> str:
    """The lines behind a change as a table. They can stand on another page than the result."""
    rows = [
        f"| {plain(p.new.label)} | {p.old.printed} | {p.new.printed} "
        f"| {money(p.effect, p.new, '+')} | [{p.new.page_pdf}]({p.new.link}) |"
        for p in change.parts
    ]
    years = f"{change.old.year} | {change.new.year}"
    return f"| Line | {years} | Effect | PDF page |\n|---|--:|--:|--:|--:|\n" + "\n".join(rows)


def _page(fact: Fact) -> tuple[str, int]:
    return fact.report, fact.page_pdf


def show_quote(finding: Finding) -> None:
    """The words of the report behind a sentence about its text."""
    passage = finding.passage
    with st.expander(f"Quote from {passage.report}, PDF page {passage.page_pdf}"):
        st.markdown(f"> {plain(finding.quote)}")
        st.markdown(
            f"**Section:** {plain(passage.section) or 'none'}, no sum checks its numbers.  \n"
            f"[Open the page]({passage.link})"
        )


def show_passages(search: SearchResult) -> None:
    """What the search looked for, and what became of every passage it found."""
    kept = f"kept {len(search.found)} of {len(search.passages)}"
    fate = f"stopped, {kept}" if search.failed else kept
    with st.expander(plain(f'Passages for "{search.topic}", {search.company}: {fate}')):
        if search.failed:
            st.markdown(f"**The search stopped:** {plain(search.failed)}")
        for queries in search.queries:
            st.markdown(f"**Searched for:** {plain('; '.join(queries))}")
        for passage in search.passages:
            st.markdown(_passage(passage))


def _passage(passage: Passage) -> str:
    scores = [f"similarity {passage.score:.2f}"]
    if passage.rerank_score is not None:
        scores.append(f"reranker {passage.rerank_score:.2f}")
    fate = "not judged"
    if passage.grade:
        fate = "kept" if passage.grade == "answers" else "dropped"
        scores.append(f"judged: {passage.grade}")
    text = " ".join(passage.text.split())
    text = f"{text[:PREVIEW]} …" if len(text) > PREVIEW else text
    where = f"[{passage.report}, PDF page {passage.page_pdf}]({passage.link})"
    return f"**{fate}**: {where}, {', '.join(scores)}\n\n> {plain(text)}"


def show_sheets(answer: Answer) -> None:
    """What the file holds, without downloading it."""
    sheets = preview(answer)
    with st.expander("See the spreadsheet here"):
        for tab, table in zip(st.tabs([*sheets]), sheets.values(), strict=True):
            look: dict[str, Any] = {
                name: st.column_config.TextColumn(alignment="right") for name in table.numbers
            }
            look["Link"] = st.column_config.LinkColumn(display_text="open the page")
            rows = [dict(zip(table.columns, row, strict=True)) for row in table.rows]
            tab.dataframe(rows, hide_index=True, column_config=look)
        st.caption("In the file, results are formulas on the figures.")


def show_answer(answer: Answer, question: str, key: str, pages: Path) -> None:
    st.markdown(answer.text)
    if answer.figures or answer.findings:
        st.download_button(
            "Download as a spreadsheet",
            workbook(question, answer),
            file_name="answer.xlsx",
            key=key,
            on_click="ignore",
        )
        show_sheets(answer)
    show_figures(answer.figures, pages)
    for finding in answer.findings:
        show_quote(finding)
