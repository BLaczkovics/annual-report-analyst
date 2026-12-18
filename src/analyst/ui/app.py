"""The Streamlit page."""

import streamlit as st

from analyst.config import Settings
from analyst.graph.build import Analyst
from analyst.graph.state import State
from analyst.llm import LLM, LLMError
from analyst.plans import ChangeStep, FactStep, NarrativeStep, RatioStep, Step
from analyst.store import Store
from analyst.types import Answer, Fact

EXAMPLE = "What were MOL's total assets in 2025?"


@st.cache_resource
def connect() -> tuple[LLM, Analyst]:
    settings = Settings.from_env()
    llm = LLM(settings)
    return llm, Analyst(llm, Store(settings.database))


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


def describe_step(step: Step) -> str:
    years = ", ".join(map(str, step.years))
    what: str
    match step:
        case FactStep():
            what = step.item
        case RatioStep():
            what = step.name
        case ChangeStep():
            what = f"change of {step.item}"
        case NarrativeStep():
            what = f'search for "{step.topic}"'
    return f"{step.company}, {what.replace('_', ' ')}, {years}"


def describe(node: str, state: State) -> str:
    """Say in one line what a node has just done."""
    if node == "plan":
        if "answer" in state:
            return "nothing to look up"
        return "; ".join(describe_step(step) for step in state["plan"].steps)
    if node in ("facts", "calculate", "research"):
        result = list(state["results"].values())[-1]
        found = [f"{fact.label} {fact.year}: {fact.amount}" for fact in result.facts]
        found += [f"not found: {name}" for name in result.missing]
        return "; ".join(found + ([result.error] if result.error else []))
    if node == "synthesise":
        return state["draft"] or "nothing to write"
    if state["problems"]:
        return "; ".join(f'rejected "{s}": {reason}' for s, reason in state["problems"].items())
    return "every figure in the draft has a source"


def show_source(fact: Fact) -> None:
    with st.expander(f"{fact.label}, {fact.year}: {fact.amount}"):
        st.markdown(
            f"**Source:** {fact.report}, PDF page {fact.page_pdf}, "
            f"printed page {fact.page_printed}  \n"
            f"**Status:** {fact.status}, read with {fact.parser}"
        )
        for check in fact.checks:
            st.markdown(f"- {'right' if check.passed else '**wrong**'}: {check.rule}")


def show_answer(answer: Answer) -> None:
    st.markdown(answer.text)
    for fact in answer.facts:
        show_source(fact)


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
llm, analyst = connect()
if llm.settings.mode == "replay":
    st.info("Replay mode: answers are recorded, no model is running.")
else:
    show_models(llm)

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
