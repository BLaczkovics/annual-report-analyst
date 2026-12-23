"""Keeps the title, and later the last question, at the top of the window.

Streamlit scrolls a page with a chat input to its end, and an answer is often longer than the
window. It has no setting for this, so a short script does it in the browser. It watches the size of
the page instead of a clock, and lets go as soon as the reader scrolls. If Streamlit builds its
pages differently one day, the script finds nothing and does nothing.
"""

import streamlit as st

# Streamlit runs a script again when it draws the page again. The number says that nothing is new.
SCRIPT = """<script>(number => {
  if (window.heldQuestion?.number === number) return;
  window.heldQuestion?.end();
  let box = document.currentScript?.parentElement;
  while (box && !['auto', 'scroll'].includes(getComputedStyle(box).overflowY))
    box = box.parentElement;
  if (!box) return;

  const atTop = () => {  // where the title or the question is at the top, null if not drawn yet
    if (!number) return 0;
    const question = document.querySelector(`.st-key-question-${number}`);
    if (!question) return null;
    const header = document.querySelector('[data-testid=stHeader]');
    const covered = Math.max(header?.getBoundingClientRect().bottom ?? 0, 0) + 8;
    return box.scrollTop + question.getBoundingClientRect().top - covered;
  };
  const free = () => null;
  let wanted = atTop, grown = Date.now();
  const hold = () => {
    if (wanted() === null) return;
    const last = box.scrollHeight - box.clientHeight;
    const place = Math.max(0, Math.min(wanted(), last));
    if (Math.abs(box.scrollTop - place) < 2) return;
    // Streamlit scrolls just after the page has grown. At any other time it is somebody else.
    if (Date.now() - grown > 1000) { wanted = free; return; }
    box.dispatchEvent(new WheelEvent('wheel'));  // ends the scrolling of Streamlit
    box.scrollTop = place;
  };
  const sizes = new ResizeObserver(() => { grown = Date.now(); hold(); });

  const touched = event => {
    if (!event.isTrusted) return;
    const isKey = event.type === 'keydown', isClick = event.type === 'pointerdown';
    const moves = isKey ? /^( |Page|Arrow|Home|End|Tab)/.test(event.key)
      : !isClick || event.target === box || event.button > 0;  // the box itself: its scroll bar
    const writes = event.target.closest?.('textarea, input');
    if (writes && (isClick || isKey && (!moves || event.key === ' '))) return;
    const here = box.scrollTop;
    wanted = moves ? free : () => here;  // a click can open a part, and the page has grown again
  };
  const signs = ['wheel', 'touchmove', 'pointerdown', 'keydown'];
  const end = () => {
    sizes.disconnect();
    box.removeEventListener('scroll', hold);
    for (const sign of signs) window.removeEventListener(sign, touched, true);
  };
  window.heldQuestion = {number, end};
  for (const part of box.children) sizes.observe(part);
  box.addEventListener('scroll', hold, {passive: true});
  for (const sign of signs) window.addEventListener(sign, touched, {capture: true, passive: true});
})(%d);</script>"""


def name(number: int) -> str:
    """The key of the box around a question. Streamlit makes a CSS class of it."""
    return f"question-{number}"


def hold(number: int) -> None:
    """Keep this question at the top until the reader scrolls. 0 is the title of the page."""
    st.html(SCRIPT % number, unsafe_allow_javascript=True)
