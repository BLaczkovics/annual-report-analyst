"""Draws the parts of an answer."""

from collections.abc import Sequence
from itertools import groupby
from pathlib import Path

import streamlit as st

from analyst.cite import cell, inputs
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
from analyst.workbook import workbook

PREVIEW = 300  # characters of a passage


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
        groups.setdefault((figure.company, name(figure), isinstance(figure, Change)), []).append(
            figure
        )
    for found in groups.values():
        with st.expander(_title(found)):
            for figure in found:
                _show_figure(figure)
            facts = {fact.id: fact for figure in found for fact in inputs(figure)}
            for (report, page), same in groupby(sorted(facts.values(), key=_page), key=_page):
                if picture := cited(pages, list(same)):
                    st.image(picture, caption=f"{report}, PDF page {page}")


def _title(figures: Sequence[Figure]) -> str:
    first = figures[0]
    if len(figures) == 1:
        return f"{first.label}, {first.company}, {first.year}: {first.amount}"
    return f"{first.label}, {first.company}: {', '.join(str(figure.year) for figure in figures)}"


def _show_figure(figure: Figure) -> None:
    """The printed figures behind a figure of the answer, and for a change every line of it."""
    ratio = figure.new if isinstance(figure, Change) else figure
    if isinstance(ratio, Calculation):
        st.markdown(f"**{figure.label}, {figure.year}: {figure.amount}**")
        st.markdown(f"**Formula:** {ratio.formula}")
    if isinstance(figure, Change) and figure.parts:
        rows = [
            f"| {cell(p.new.label)} | {p.old.printed} | {p.new.printed} "
            f"| {money(p.effect, p.new, '+')} |"
            for p in figure.parts
        ]
        head = f"| Line | {figure.old.year} | {figure.new.year} | Effect |\n|---|--:|--:|--:|\n"
        st.markdown(head + "\n".join(rows))
    for fact in inputs(figure):
        show_fact(fact)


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
    """What the search looked for, and what became of every passage it judged."""
    kept, judged = len(search.found), len(search.passages)
    label = f'Passages for "{search.topic}", {search.company}: kept {kept} of {judged}'
    with st.expander(label):
        for queries in search.queries:
            st.markdown(f"**Searched for:** {plain('; '.join(queries))}")
        for passage in search.passages:
            st.markdown(_passage(passage))


def _passage(passage: Passage) -> str:
    fate = "kept" if passage.grade == "answers" else "dropped"
    scores = [f"similarity {passage.score:.2f}"]
    if passage.rerank_score is not None:
        scores.append(f"reranker {passage.rerank_score:.2f}")
    scores.append(f"judged: {passage.grade or 'not judged'}")
    text = " ".join(passage.text.split())
    text = f"{text[:PREVIEW]} …" if len(text) > PREVIEW else text
    where = f"[{passage.report}, PDF page {passage.page_pdf}]({passage.link})"
    return f"**{fate}**: {where}, {', '.join(scores)}\n\n> {plain(text)}"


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
    show_figures(answer.figures, pages)
    for finding in answer.findings:
        show_quote(finding)
