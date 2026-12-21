"""The second round of the checking time: a fair draw, one try, and a rule for the result."""

import time
from collections import Counter
from pathlib import Path

import pytest

from analyst.config import Settings
from analyst.store import Store
from evaluation import timing
from evaluation.timing import Answer, Round, draw, fact_of, is_right, lines, play, report, verdict

STORE = Store(Settings().database)
POOL = lines(STORE)


class Keyboard:
    """Types prepared answers. Every key press takes one second."""

    def __init__(self, *typed: str) -> None:
        self.typed, self.now = list(typed), 0.0

    def read(self, _: str) -> str:
        self.now += 1
        return self.typed.pop(0)

    def clock(self) -> float:
        return self.now


@pytest.mark.req("EV-10")
@pytest.mark.parametrize("number", range(50))
def test_both_ways_get_the_same_lines(number: int) -> None:
    cards = draw(number, POOL, STORE.companies)
    assert [card.way for card in cards] == ["pdf", "app", "app", "pdf"] * 2 + ["pdf", "app"]
    for first, second in zip(cards[::2], cards[1::2], strict=True):
        assert first.item == second.item and first.company != second.company
    assert len({card.item for card in cards}) == 5
    assert set(Counter((card.way, card.company) for card in cards).values()) == {2, 3}
    assert cards == draw(number, POOL, STORE.companies)


@pytest.mark.req("EV-10")
def test_lines_of_the_first_round_are_not_drawn_again() -> None:
    assert {name: len(items) for name, items in POOL.items()} == {
        "balance sheet": 12,
        "income statement": 6,
        "cash flow statement": 5,
    }
    assert not {item for items in POOL.values() for item in items} & set(timing.LEFT_OUT)


def test_value_counts_as_printed_without_sign_and_either_page_is_right() -> None:
    card = next(card for card in draw(1, POOL, STORE.companies) if card.company == "MVM")
    fact = fact_of(STORE, card)
    assert fact.page_pdf != fact.page_printed
    assert is_right(Answer(value=fact.printed, page=str(fact.page_pdf)), fact)
    assert is_right(Answer(value=f"-{fact.printed} million", page=f"p. {fact.page_printed}"), fact)
    assert not is_right(Answer(value=fact.printed, page="999"), fact)
    assert not is_right(Answer(value=f"{fact.printed}0", page=str(fact.page_pdf)), fact)


@pytest.mark.req("EV-10")
def test_round_is_drawn_once_and_a_broken_off_figure_counts_as_not_found(tmp_path: Path) -> None:
    path = tmp_path / "timing.json"
    # Enter, practice card, a word that is no number, the number, then one figure and a crash
    keys = Keyboard("", "12,345", "7", "seven", "7", "", "1,000", "10", "")
    with pytest.raises(IndexError):
        play(path, STORE, keys.read, keys.clock)
    left = Round.model_validate_json(path.read_text())
    assert left.number == 7
    assert left.answers == [Answer(seconds=2, value="1,000", page="10"), Answer()]

    keys = Keyboard(*["", "1,000", "10"] * 7, "", "")  # the last one is given up
    done = play(path, STORE, keys.read, keys.clock)
    assert done.cards == left.cards and done.answers[:2] == left.answers
    assert [answer.seconds for answer in done.answers] == [2, 90, *[2] * 7, 90]

    nothing = Keyboard()
    assert play(path, STORE, nothing.read, nothing.clock) == done
    assert report(done, STORE).count("not found") == 3  # two figures and the name of the row


def test_clock_stops_at_the_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(timing, "LIMIT", 0.05)

    def slow(_: str) -> str:
        time.sleep(5)
        return "1"

    start = time.monotonic()
    assert timing.ask("card", slow, time.monotonic).value == ""
    assert time.monotonic() - start < 2


@pytest.mark.req("EV-10")
@pytest.mark.parametrize(
    ("app", "pdf", "wrong_app", "result"),
    [
        ([1, 1, 1, 1, 1], [2, 2, 2, 2, 2], 0, "The app was quicker for this person"),
        ([2, 2, 2, 2, 2], [1, 1, 1, 1, 1], 0, "The PDF was quicker for this person"),
        ([1, 1, 1, 1, 2], [2, 2, 2, 2, 1], 0, "No clear difference"),
        ([1, 1, 1, 1, 2], [2, 2, 2, 2, 2], 0, "No clear difference"),
        ([1, 1, 1, 1, 1], [2, 2, 2, 2, 2], 1, "No clear difference"),
    ],
)
def test_winner_needs_every_pair_and_no_more_errors(
    app: list[float], pdf: list[float], wrong_app: int, result: str
) -> None:
    pairs: list[dict[timing.Way, tuple[float, bool]]] = [
        {"app": (one, place >= wrong_app), "pdf": (two, True)}
        for place, (one, two) in enumerate(zip(app, pdf, strict=True))
    ]
    assert result in verdict(pairs)
