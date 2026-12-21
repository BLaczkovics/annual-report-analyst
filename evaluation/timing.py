"""Time one person finding figures and their pages, with the app and in the PDF alone (EV-10).

    python -m evaluation.timing            draw ten figures, time them, or show the result
    python -m evaluation.timing --lines    the lines the figures are drawn from

The rules are in docs/evaluation.md and were fixed before the draw. The person names the number that
decides the draw. There is one round: the script does not draw again, and a figure that was started
and not finished counts as not found.
"""

import re
import signal
import sys
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from random import Random
from statistics import median
from typing import Literal, get_args

from pydantic import Field

from analyst.config import Settings
from analyst.store import Store
from analyst.types import Fact, Item
from evaluation.questions import Strict

RESULT = Path(__file__).with_name("results") / "timing.json"
YEAR = 2025
LIMIT = 90.0  # seconds
WAYS = {"app": "with the APP", "pdf": "in the PDF alone"}
Way = Literal["app", "pdf"]
FIRST: tuple[Way, ...] = (
    "pdf",
    "app",
    "pdf",
    "app",
    "pdf",
)  # of each pair, the app began last time

STATEMENTS = {
    "balance_sheet": "balance sheet",
    "income_statement": "income statement",
    "comprehensive_income": "income statement",
    "cash_flow": "cash flow statement",
}
DRAWN = {"balance sheet": 2, "income statement": 2, "cash flow statement": 1}
LEFT_OUT: dict[Item, str] = {
    "inventories": "timed in the first round",
    "income_tax": "timed in the first round",
    "capital_expenditure": "timed in the first round",
    "dividends_paid": "timed in the first round",
    "depreciation": "timed in the first round",
    "earnings_per_share": "MVM does not have it",
    "net_profit_to_owners": "MOL prints the name of the line twice",
    "cash_flow_before_working_capital": "the app was given this name after an earlier trial",
    "total_assets": "an example on the first page of the app",
}


class Card(Strict):
    way: Way
    company: str
    item: Item


class Answer(Strict):
    """A figure that was started. Until it is finished, it counts as not found."""

    seconds: float = LIMIT
    value: str = ""
    page: str = ""


class Round(Strict):
    number: int  # named by the person
    cards: list[Card]
    answers: list[Answer] = Field(default_factory=list)


class TimeIsUp(Exception):
    pass


def lines(store: Store) -> dict[str, list[Item]]:
    """The lines to draw from, by statement. Both companies have each of them."""
    found: dict[str, list[Item]] = {statement: [] for statement in DRAWN}
    for item in sorted(get_args(Item)):
        facts = [store.fact(company, item, YEAR) for company in store.companies]
        if item not in LEFT_OUT and all(fact and fact.status == "validated" for fact in facts):
            found[STATEMENTS[facts[0].statement if facts[0] else ""]].append(item)
    return found


def draw(number: int, pool: dict[str, list[Item]], companies: list[str]) -> list[Card]:
    """Five lines, each for both companies: one with the app and one in the PDF."""
    random = Random(number)
    items = [item for name, count in DRAWN.items() for item in random.sample(pool[name], count)]
    random.shuffle(items)
    turn = random.randrange(2)
    cards = []
    for place, (item, first) in enumerate(zip(items, FIRST, strict=True)):
        app, pdf = companies[(turn + place) % 2], companies[(turn + place + 1) % 2]
        pair = [Card(way="app", company=app, item=item), Card(way="pdf", company=pdf, item=item)]
        cards += sorted(pair, key=lambda card: card.way != first)
    return cards


def is_right(answer: Answer, fact: Fact) -> bool:
    """The digits as printed, without sign, and one of the two numbers of the page."""
    value = re.sub(r"\D", "", answer.value)
    page = re.sub(r"\D", "", answer.page)
    return value == re.sub(r"\D", "", fact.printed) and page in (
        str(fact.page_pdf),
        str(fact.page_printed),
    )


@contextmanager
def limit(seconds: float) -> Iterator[None]:
    """Break off waiting for the keyboard when the time is up."""

    def stop(*_: object) -> None:
        raise TimeIsUp

    before = signal.signal(signal.SIGALRM, stop)
    signal.setitimer(signal.ITIMER_REAL, seconds)
    try:
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, before)


def ask(card: str, read: Callable[[str], str], clock: Callable[[], float]) -> Answer:
    """Show a card and time the answer. The clock stops when the page has been typed."""
    print(f"\n{card}")
    start = clock()
    try:
        with limit(LIMIT):
            value = read("  Value: ").strip()
            page = read("  Page:  ").strip() if re.search(r"\d", value) else ""
    except TimeIsUp:
        print("\n  90 seconds are over. This counts as not found.")
        return Answer()
    seconds = round(clock() - start, 1)
    if not value or not page or seconds >= LIMIT:
        return Answer(value=value, page=page)
    print(f"  {seconds} seconds")
    return Answer(seconds=seconds, value=value, page=page)


def text(card: Card, fact: Fact, place: int) -> str:
    statement = STATEMENTS[fact.statement]
    return (
        f"{place} of 10, {WAYS[card.way]}\n"
        f"  {card.company}, {statement}, {YEAR}: {' '.join(fact.label.split())}"
    )


def play(path: Path, store: Store, read: Callable[[str], str], clock: Callable[[], float]) -> Round:
    """Draw once, then ask what is still open. Every step is saved, so nothing can be repeated."""

    def save() -> None:
        path.write_text(current.model_dump_json(indent=2) + "\n", encoding="utf-8")

    if path.exists():
        current = Round.model_validate_json(path.read_text(encoding="utf-8"))
    else:
        print(START)
        read("Press Enter for a practice card. It does not count. ")
        ask("Practice\n  Type the value 12,345 and the page 7", read, clock)
        number = ""
        while not re.fullmatch(r"\d+", number):
            number = read("\nName any whole number. It decides which figures are drawn: ").strip()
        current = Round(number=int(number), cards=draw(int(number), lines(store), store.companies))
        save()
    while len(current.answers) < len(current.cards):
        card = current.cards[len(current.answers)]
        read(f"\nNext {WAYS[card.way]}. Press Enter to see the card and start the clock. ")
        current.answers.append(Answer())
        save()
        shown = text(card, fact_of(store, card), len(current.answers))
        current.answers[-1] = ask(shown, read, clock)
        save()
    return current


def fact_of(store: Store, card: Card) -> Fact:
    fact = store.fact(card.company, card.item, YEAR)
    if fact is None:
        raise LookupError(f"{card.company} has no {card.item} for {YEAR}")
    return fact


def verdict(pairs: list[dict[Way, tuple[float, bool]]]) -> str:
    """One way is called quicker only if it won every pair and has no more errors."""
    wins = {way: sum(pair[way][0] < pair[other][0] for pair in pairs) for way, other in OTHER}
    errors = {way: sum(not pair[way][1] for pair in pairs) for way, _ in OTHER}
    count = f"The app was quicker in {wins['app']} of {len(pairs)} pairs, the PDF in {wins['pdf']}."
    for way, other in OTHER:
        if wins[way] == len(pairs) and errors[way] <= errors[other]:
            name = "The app" if way == "app" else "The PDF"
            return f"{count} {name} was quicker for this person on these figures."
    return f"{count} No clear difference."


OTHER: tuple[tuple[Way, Way], ...] = (("app", "pdf"), ("pdf", "app"))


def report(current: Round, store: Store) -> str:
    rows = [
        f"Drawn with the number {current.number}.",
        "",
        "| No. | Way | Company | Line | Seconds | Value and page |",
        "|--:|---|---|---|--:|---|",
    ]
    done: list[tuple[Card, float, bool]] = []
    for place, (card, answer) in enumerate(zip(current.cards, current.answers, strict=True), 1):
        fact = fact_of(store, card)
        right = is_right(answer, fact)
        done.append((card, answer.seconds, right))
        typed = f"{answer.value}, p. {answer.page}" if answer.page else "not found"
        outcome = (
            "right" if right else f"wrong: {typed}. Printed: {fact.printed}, p. {fact.page_pdf}"
        )
        label = " ".join(fact.label.split())
        rows.append(
            f"| {place} | {card.way} | {card.company} | {label} | {answer.seconds:.1f} |"
            f" {outcome} |"
        )
    rows += ["", "| | App | PDF alone |", "|---|--:|--:|"]
    times = {way: [seconds for card, seconds, _ in done if card.way == way] for way, _ in OTHER}
    wrong = {way: sum(card.way == way and not right for card, _, right in done) for way, _ in OTHER}
    rows.append(f"| Seconds, all five | {sum(times['app']):.1f} | {sum(times['pdf']):.1f} |")
    rows.append(f"| Seconds, median | {median(times['app']):.1f} | {median(times['pdf']):.1f} |")
    rows.append(f"| Wrong or not found | {wrong['app']} | {wrong['pdf']} |")
    pairs = [
        {card.way: (seconds, right) for card, seconds, right in done[place : place + 2]}
        for place in range(0, len(done), 2)
    ]
    return "\n".join([*rows, "", verdict(pairs)])


START = """Ten figures of 2025, five with the app and five in the PDF alone.

Before you start: open both PDFs of 2025, search each for the word auditor until the search has
finished, and ask the app one question about the text of a report.

For each figure: find it, see it in the balance sheet, income statement or cash flow statement of
the group, then type its value and its page. The PDF page or the printed page, both are fine.
  In the PDF: search, contents or scrolling, as you like, but not the app.
  With the app: type a question and look at the marked line. If it does not help, go on in the PDF.
If you cannot find it, press Enter without a value. After 90 seconds it counts as not found.
You can rest between two figures. A figure cannot be repeated.
"""


def main() -> None:
    store = Store(Settings.from_env().database)
    if "--lines" in sys.argv:
        for statement, items in lines(store).items():
            print(f"{statement}, {DRAWN[statement]} of {len(items)}: {', '.join(items)}")
        return
    print(report(play(RESULT, store, input, time.monotonic), store))


if __name__ == "__main__":
    main()
