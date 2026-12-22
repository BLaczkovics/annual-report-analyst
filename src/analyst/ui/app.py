"""The Streamlit page."""

from collections.abc import Sequence

import streamlit as st

from analyst.compose import plain
from analyst.config import Settings
from analyst.graph.build import Analyst
from analyst.llm import LLM, LLMError
from analyst.rag.graph import Searcher
from analyst.rag.rerank import Reranker
from analyst.store import Store
from analyst.ui import path, scroll
from analyst.ui.comparison import offer_all_figures
from analyst.ui.show import show_answer, show_passages
from analyst.ui.start import CANNOT, DECISIONS, EVALUATION, EXAMPLES, as_recorded, coverage
from analyst.ui.turn import Turn


@st.cache_resource
def connect() -> tuple[LLM, Reranker, Store, Analyst]:
    """What all visitors share."""
    settings = Settings.from_env()
    llm, store, reranker = LLM(settings), Store(settings.database), Reranker(settings)
    return llm, reranker, store, Analyst(llm, store, Searcher(llm, reranker, store))


def lock(is_waiting: bool) -> None:
    """Allow no question while a model is not even downloaded.

    The page is built anew only if it already stands there the other way round. While it is being
    built, the examples and the input come after this, and a question just typed must not get lost.
    """
    st.session_state.is_waiting = is_waiting
    if st.session_state.get("drawn_waiting", is_waiting) != is_waiting:
        st.rerun()


@st.fragment(run_every=5)
def show_models(llm: LLM) -> None:
    """Say whether the models can be used, and load them if they are not loaded yet."""
    try:
        states = llm.states()
        if missing := [state.name for state in states if not state.installed]:
            lock(True)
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
        lock(False)  # the server can come back at any time
        st.error(str(error))
        return
    lock(False)
    slow = [state.name for state in states if (state.gpu_share or 0) < 1]
    if slow:
        st.warning(f"{' and '.join(slow)}: not completely on a GPU, so answers take much longer.")
    else:
        st.success("Models are loaded on the GPU.")


def show_question(turn: Turn, number: int) -> None:
    with st.container(key=scroll.name(number)):
        st.chat_message("user").markdown(plain(turn.question))


def show_path(turn: Turn) -> None:
    """The way through the graph of the agent, below the steps."""
    if len(turn.path) > 1:
        words = path.in_words(turn.path)
        ways = [(edge.source, edge.target) for edge in analyst.picture().edges]
        st.graphviz_chart(path.dot(ways, turn.path), alt=words)
        st.caption(f"The way of this question: {words}. Thin and grey: the other ways it can go.")


def show(turn: Turn, number: int) -> None:
    """Draw a turn that has ended. The live one has the same parts in the same places."""
    show_question(turn, number)
    with st.chat_message("assistant"):
        is_whole = turn.is_finished and not turn.error
        with st.status(turn.label, state="complete" if is_whole else "error"):
            for step in turn.steps:
                st.markdown(step)
            show_path(turn)
        if turn.error:
            st.error(turn.error)
        for search in turn.searches:
            show_passages(search)
        if turn.warning:
            st.warning(turn.warning)
        if turn.note:
            st.info(turn.note)
        if turn.answer:
            show_answer(turn.answer, turn.question, f"download-{number}", PAGES)


def run(turn: Turn, number: int) -> None:
    """Answer a question, and show each step as it happens."""
    show_question(turn, number)
    with st.chat_message("assistant"), st.status("Working", expanded=True) as status:
        shown = 0
        for node in turn.run(analyst):
            for step in turn.steps[shown:]:
                st.markdown(step)
            shown = len(turn.steps)
            status.update(label=f"Working: {node}", expanded=True)  # it closes without this


def ask_button(question: str) -> None:
    st.button(
        question,
        on_click=st.session_state.update,
        args=({"asked": question},),
        disabled=st.session_state.get("is_waiting", False),
    )


def offer(questions: Sequence[tuple[str, str]]) -> None:
    """One row for each question, with what it shows in front."""
    for kind, question in questions:
        what, button = st.columns([1, 3], vertical_alignment="center")
        what.markdown(f"**{kind}**")
        with button:
            ask_button(question)


def show_start(store: Store, replay: bool) -> None:
    st.markdown("I answer questions about these annual reports:")
    st.markdown(coverage(store.reports, store.figure_years))
    st.markdown(
        "Every figure comes with its page, and with the sums that confirm it where the report has"
        " them. For example:"
    )
    offer(EXAMPLES)
    if replay:
        st.markdown(
            "In others I have to decide something: search again, correct a sentence, refuse. These"
            " were chosen because they show it well, not to tell how often an answer is good:"
        )
        offer(DECISIONS)
        with st.expander(
            f"The {len(EVALUATION)} questions of the evaluation, with good and bad answers"
        ):
            st.markdown(
                "These are hard. They were chosen by a rule fixed beforehand, and all of them are"
                " here. `docs/evaluation.md` says how the answers were scored."
            )
            for question in EVALUATION:
                ask_button(question)
    offer_all_figures(store)
    st.markdown(CANNOT)


def show_recorded() -> None:
    """The same questions below the answers, so that nobody has to go back for the next one."""
    with st.expander("All recorded questions"):
        for title, questions in (
            ("Examples", [question for _, question in EXAMPLES]),
            ("Chosen to show a decision", [question for _, question in DECISIONS]),
            ("The evaluation, with good and bad answers", EVALUATION),
        ):
            st.markdown(f"**{title}**")
            for question in questions:
                ask_button(question)


st.set_page_config(page_title="Annual Report Analyst")
st.title("Annual Report Analyst")
llm, reranker, store, analyst = connect()
PAGES = llm.settings.database.parent / "pages"
if llm.settings.mode == "replay":
    st.info(
        "Replay mode: answers are recorded, no model is running. Only the questions offered on this"
        " page can be answered. No published result comes from this mode."
    )
else:
    st.session_state.pop("drawn_waiting", None)
    show_models(llm)
    try:
        reranker.load()  # does nothing the second time
    except LLMError as error:
        st.warning(f"The text of the reports cannot be searched. {error}")

history: list[Turn] = st.session_state.setdefault("history", [])
top = st.empty()
with top:
    scroll.hold(len(history))
start = st.empty()  # keeps its place, so nothing of it stays on the page while it is replaced
for number, turn in enumerate(history, 1):
    show(turn, number)

is_waiting = st.session_state.get("is_waiting", False)
typed = st.chat_input(EXAMPLES[0][1], disabled=is_waiting)
st.session_state.drawn_waiting = is_waiting
question = typed or st.session_state.pop("asked", None)
if question:
    start.empty()
    is_replay = llm.settings.mode == "replay"
    if is_replay:  # the page and the file show the wording that was answered
        question = as_recorded(question)
    turn = Turn(question, recorded=is_replay)
    history.append(turn)  # before it is answered: a question in between ends this run
    with top:
        scroll.hold(len(history))
    run(turn, len(history))
    st.rerun()  # draws the finished turn as it will stay
elif not history:
    with start.container():
        show_start(store, replay=llm.settings.mode == "replay")
elif llm.settings.mode == "replay":
    show_recorded()
if history:
    offer_all_figures(store, below_answers=True)
