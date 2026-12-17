"""The Streamlit page."""

import streamlit as st

from analyst.config import Settings
from analyst.llm import LLM, LLMError


@st.cache_resource
def connect() -> LLM:
    return LLM(Settings.from_env())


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


st.set_page_config(page_title="Annual Report Analyst")
st.title("Annual Report Analyst")
llm = connect()
if llm.settings.mode == "replay":
    st.info("Replay mode: answers are recorded, no model is running.")
else:
    show_models(llm)
