"""The Streamlit page."""

import streamlit as st

from analyst.compose import plain
from analyst.config import Settings
from analyst.graph.build import Analyst
from analyst.llm import LLM, LLMError
from analyst.rag.graph import Searcher
from analyst.rag.rerank import Reranker
from analyst.store import Store
from analyst.ui.show import show_answer, show_passages
from analyst.ui.start import CANNOT, EXAMPLES, coverage
from analyst.ui.turn import Turn


@st.cache_resource
def connect() -> tuple[LLM, Reranker, Store, Analyst]:
    """What all visitors share."""
    settings = Settings.from_env()
    llm, store, reranker = LLM(settings), Store(settings.database), Reranker(settings)
    return llm, reranker, store, Analyst(llm, store, Searcher(llm, reranker, store))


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


def show(turn: Turn, key: str) -> None:
    """Draw a turn that has ended. The live one has the same parts in the same places."""
    st.chat_message("user").markdown(plain(turn.question))
    with st.chat_message("assistant"):
        is_whole = turn.is_finished and not turn.error
        with st.status(turn.label, state="complete" if is_whole else "error"):
            for step in turn.steps:
                st.markdown(step)
        if turn.error:
            st.error(turn.error)
        for search in turn.searches:
            show_passages(search)
        if turn.answer:
            show_answer(turn.answer, turn.question, key, PAGES)


def run(turn: Turn) -> None:
    """Answer a question, and show each step as it happens."""
    st.chat_message("user").markdown(plain(turn.question))
    with st.chat_message("assistant"), st.status("Working", expanded=True) as status:
        shown = 0
        for node in turn.run(analyst):
            for step in turn.steps[shown:]:
                st.markdown(step)
            shown = len(turn.steps)
            status.update(label=f"Working: {node}", expanded=True)  # it closes without this


def show_start(store: Store) -> None:
    st.markdown("I answer questions about these annual reports:")
    st.markdown(coverage(store.reports, store.figure_years))
    st.markdown("Every figure comes with its page and the sums that confirm it. For example:")
    for kind, example in EXAMPLES:
        what, button = st.columns([1, 3], vertical_alignment="center")
        what.markdown(f"**{kind}**")
        button.button(example, on_click=st.session_state.update, args=({"asked": example},))
    st.markdown(CANNOT)


st.set_page_config(page_title="Annual Report Analyst")
st.title("Annual Report Analyst")
llm, reranker, store, analyst = connect()
PAGES = llm.settings.database.parent / "pages"
if llm.settings.mode == "replay":
    st.info("Replay mode: answers are recorded, no model is running.")
else:
    show_models(llm)
    try:
        reranker.load()  # does nothing the second time
    except LLMError as error:
        st.warning(f"The text of the reports cannot be searched. {error}")

history: list[Turn] = st.session_state.setdefault("history", [])
start = st.empty()  # keeps its place, so nothing of it stays on the page while it is replaced
for number, turn in enumerate(history):
    show(turn, key=f"download-{number}")

question = st.chat_input(EXAMPLES[0][1]) or st.session_state.pop("asked", None)
if question:
    start.empty()
    turn = Turn(question)
    history.append(turn)  # before it is answered: a question in between ends this run
    run(turn)
    st.rerun()  # draws the finished turn as it will stay
elif not history:
    with start.container():
        show_start(store)
