"""Compare the app's ratios and changes with those worked out by hand from the printed reports.

python -m evaluation.calculations
"""

import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import yaml

from analyst.config import Settings
from analyst.store import Store
from analyst.tools import compute_ratio, explain_change
from analyst.types import Calculation, money, rounded

BY_HAND = Path(__file__).parents[1] / "tests" / "by_hand" / "calculations.yaml"


def load() -> dict[str, list[dict[str, Any]]]:
    found: dict[str, list[dict[str, Any]]] = yaml.safe_load(BY_HAND.read_text(encoding="utf-8"))
    return found


def shown(calculation: Calculation) -> str:
    """As in the table made by hand, which leaves out the unit of money."""
    return calculation.amount.removeprefix("HUF ").removesuffix(" million")


def compare(store: Store) -> Iterator[tuple[str, str, str, str]]:
    """What is compared, the calculation by hand, its result, and the result of the app."""
    by_hand = load()
    for group in ("ratios", "originals"):
        for case in by_hand[group]:
            (found,) = compute_ratio(
                store, case["company"], case["ratio"], [case["year"]]
            ).calculations
            if group == "originals":
                assert found.original is not None
                found = found.original
            what = f"{case['company']} {case['ratio']} {case['year']}, report {case['report']}"
            yield what, case["calculation"], case["result"], shown(found)
    for case in by_hand["changes"]:
        (change,) = explain_change(
            store, case["company"], case["result"], [case["from"], case["to"]]
        ).changes
        what = f"{case['company']} {case['result']} {case['from']} to {case['to']}"
        share = f"{rounded(change.share * 100, 1)}%" if change.share is not None else "none"
        amount = money(change.value, change.new).removeprefix("HUF ").removesuffix(" million")
        yield what, "change", f"{case['change']} ({case['percent']})", f"{amount} ({share})"
        effects = [money(p.effect, p.new) for p in change.parts]
        parts = sorted(e.removeprefix("HUF ").removesuffix(" million") for e in effects)
        yield what, "its lines", "; ".join(sorted(case["parts"].values())), "; ".join(parts)


def main() -> int:
    rows = list(compare(Store(Settings.from_env().database)))
    wrong = [row for row in rows if row[2] != row[3]]
    print(f"- Compared: {len(rows)}, different: {len(wrong)}\n")
    print("| What | By hand | Result by hand | Result of the app | |")
    print("|---|---|---|---|---|")
    for row in rows:
        print(f"| {' | '.join(row)} | {'**different**' if row in wrong else 'equal'} |")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
