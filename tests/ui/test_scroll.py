"""The page is told where to begin. `docs/evidence/T33/top.py` looks at it in a real browser."""

import pytest
from streamlit.testing.v1 import AppTest

from analyst.ui.start import EXAMPLES
from tests.ui.test_app import open_page


def told(page: AppTest) -> str:
    """The script on the page. There is never more than one."""
    (script,) = [one.proto.body for one in page.get("html") if "<script>" in one.proto.body]
    return str(script)


@pytest.mark.req("UI-1", "UI-8")
def test_page_begins_at_its_title_and_then_at_the_last_question(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    page = open_page(monkeypatch, "replay")
    assert told(page).endswith("(0);</script>")
    for number, (_, question) in enumerate(EXAMPLES[:2], 1):
        page.chat_input[0].set_value(question).run(timeout=30)
        assert not page.exception
        assert told(page).endswith(f"({number});</script>")


@pytest.mark.req("UI-1")
def test_page_drawn_again_is_told_the_same(monkeypatch: pytest.MonkeyPatch) -> None:
    """The browser takes the same number as nothing new, so a click in a box moves nothing."""
    page = open_page(monkeypatch, "replay")
    page.chat_input[0].set_value(EXAMPLES[0][1]).run(timeout=30)
    before = told(page)
    page.run(timeout=30)
    assert told(page) == before
