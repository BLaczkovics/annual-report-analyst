"""The Streamlit page."""

import streamlit as st

from analyst.cite import inputs
from analyst.compose import plain
from analyst.config import Settings
from analyst.graph.build import Analyst
from analyst.graph.state import State
from analyst.llm import LLM, LLMError
from analyst.rag.graph import Searcher
from analyst.rag.rerank import Reranker
from analyst.store import Store
from analyst.types import Answer, Calculation, Change, Fact, Figure, Finding, money
from analyst.ui.describe import cell, describe

EXAMPLE = "What were MOL's total assets in 2025?"


@st.cache_resource
def connect() -> tuple[LLM, Reranker, Analyst]:
    """What all visitors share."""
    settings = Settings.from_env()
    llm, store, reranker = LLM(settings), Store(settings.database), Reranker(settings)
    return llm, reranker, Analyst(llm, store, Searcher(llm, reranker, store))


@st.fragment(run_every=5)
def show_models(llm: LLM) -> None:
    """Say whether the models can be used, and load them if they are not loaded yet."""
    try:
        states = llm.states()
        if missing := [state.name for state in states if not state.installed]:
            st.info(
                f"Waiting for {' and '.join(missing)}. The first start downloads 6.4 GB;"
                " `docker compose logs -f models` shows how far it is."
            )
            return
        if any(state.gpu_share is None for state in states):
            with st.spinner("Loading the models. On the first start this can take a few minutes."):
                llm.load()
            states = llm.states()
    except LLMError as error:
        st.error(str(error))
        return
    slow = [state.name for state in states if (state.gpu_share or 0) < 1]
    if slow:
        st.warning(f"{' and '.join(slow)}: not completely on a GPU, so answers take much longer.")
    else:
        st.success("Models are loaded on the GPU.")


def show_fact(fact: Fact) -> None:
    st.markdown(
        f"**{fact.label}, {fact.year}: {fact.amount}**  \n"
        f"**Source:** {fact.report}, PDF page {fact.page_pdf}, "
        f"printed page {fact.page_printed}  \n"
        f"**Status:** {fact.status}, read with {fact.parser}"
    )
    for check in fact.checks:
        st.markdown(f"- {'right' if check.passed else '**wrong**'}: {check.rule}")


def show_source(figure: Figure) -> None:
    """The printed figures behind a figure of the answer, and for a change every line of it."""
    with st.expander(f"{figure.label}, {figure.company}, {figure.year}: {figure.amount}"):
        ratio = figure.new if isinstance(figure, Change) else figure
        if isinstance(ratio, Calculation):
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


def show_quote(finding: Finding) -> None:
    """The words of the report behind a sentence about its text."""
    passage = finding.passage
    with st.expander(f"Quote from {passage.report}, PDF page {passage.page_pdf}"):
        st.markdown(f"> {plain(finding.quote)}")
        st.markdown(f"**Section:** {plain(passage.section) or 'none'}, no sum checks its numbers")


def show_answer(answer: Answer) -> None:
    st.markdown(answer.text)
    for figure in answer.figures:
        show_source(figure)
    for finding in answer.findings:
        show_quote(finding)


def ask(analyst: Analyst, question: str) -> Answer | None:
    with st.status("Working on it", expanded=True) as status:
        state: State = {}
        try:
            for node, state in analyst.stream(question):
                timing = state["timings"][-1]
                st.markdown(f"**{node}** ({timing.seconds:.1f} s): {describe(node, state)}")
        except LLMError as error:
            status.update(label="Stopped", state="error")
            st.error(str(error))
            return None
        seconds = sum(timing.seconds for timing in state["timings"])
        status.update(label=f"Done in {seconds:.1f} s", state="complete", expanded=False)
    return state["answer"]


st.set_page_config(page_title="Annual Report Analyst")
st.title("Annual Report Analyst")
llm, reranker, analyst = connect()
if llm.settings.mode == "replay":
    st.info("Replay mode: answers are recorded, no model is running.")
else:
    show_models(llm)
    try:
        reranker.load()  # does nothing the second time
    except LLMError as error:
        st.warning(f"The text of the reports cannot be searched. {error}")

history: list[tuple[str, Answer]] = st.session_state.setdefault("history", [])
for old_question, old_answer in history:
    st.chat_message("user").write(old_question)
    with st.chat_message("assistant"):
        show_answer(old_answer)

if question := st.chat_input(EXAMPLE):
    st.chat_message("user").write(question)
    with st.chat_message("assistant"):
        if answer := ask(analyst, question):
            show_answer(answer)
            history.append((question, answer))
