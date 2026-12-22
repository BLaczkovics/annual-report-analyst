"""A picture of a page is drawn once, and again only for other figures on it."""

from collections.abc import Sequence
from pathlib import Path

import pytest
import streamlit as st

from analyst.config import Settings
from analyst.pictures import cited
from analyst.store import Store
from analyst.tools import lookup_fact
from analyst.types import Fact, Item
from analyst.ui import show
from tests.ui.test_app import open_page

DATA = Settings().database
PAGES = DATA.parent / "pages"


@pytest.fixture(autouse=True)
def nothing_kept() -> None:
    st.cache_data.clear()


@pytest.mark.req("UI-5")
def test_pictures_of_old_answers_are_not_drawn_again(monkeypatch: pytest.MonkeyPatch) -> None:
    drawn: list[list[str]] = []

    def watched(folder: Path, facts: Sequence[Fact]) -> bytes | None:
        drawn.append([fact.id for fact in facts])
        return cited(folder, facts)

    monkeypatch.setattr(show, "cited", watched)
    page = open_page(monkeypatch, "replay")
    page.chat_input[0].set_value("MVM net debt 2025").run(timeout=30)
    assert not page.exception
    page.run(timeout=30)
    assert len(drawn) == 2, "debt is on one page, cash on another"


@pytest.mark.req("UI-5")
def test_other_figures_on_the_same_page_have_a_picture_of_their_own() -> None:
    def facts(*items: Item) -> list[Fact]:
        return [f for item in items for f in lookup_fact(Store(DATA), "MOL", item, [2025]).facts]

    one, other, both = facts("total_assets"), facts("cash"), facts("total_assets", "cash")
    assert len({(fact.report, fact.page_pdf) for fact in both}) == 1, "all on one page"
    pictures = [show.picture(PAGES, marked) for marked in (one, other, both)]
    assert len(set(pictures)) == 3
    assert pictures == [cited(PAGES, marked) for marked in (one, other, both)]
