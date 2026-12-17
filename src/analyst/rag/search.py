"""Find passages by meaning and by exact words.

Vectors find a passage that says the same in other words, but they blur fixed terms such as
"margin call" or "related party". Counting words finds exactly these. Each way gives a list, and
a passage near the top of either list comes near the top of the result.
"""

import math
import re
from collections import Counter, defaultdict
from collections.abc import Sequence

from analyst.llm import LLM
from analyst.store import Store
from analyst.types import Company, Passage

# The usual values from the literature, not adjusted to our questions.
REPEATS = 1.2  # BM25, k1: how much a word counts that occurs more than once
LENGTH = 0.75  # BM25, b: how much a long passage is held back
SMOOTHING = 60  # reciprocal rank fusion, k: how much the first places count more than the next

_SMALL_WORDS = frozenset(
    ["a", "an", "and", "any", "are", "as", "at", "be", "been", "but", "by", "can", "could", "did", "do", "does", "for", "from", "had", "has", "have", "how", "i", "if", "in", "is", "it", "its", "me", "much", "my", "no", "not", "of", "on", "or", "our", "s", "should", "so", "some", "than", "that", "the", "their", "them", "then", "there", "these", "they", "this", "those", "to", "us", "was", "we", "were", "what", "when", "where", "which", "who", "why", "will", "with", "would", "you", "your"]
)


def terms(text: str) -> list[str]:
    """The words that count, in small letters and without the s of a plural."""
    words = (word for word in re.findall(r"\w+", text.lower()) if word not in _SMALL_WORDS)
    return [
        word[:-1] if len(word) > 3 and word.endswith("s") and not word.endswith("ss") else word
        for word in words
    ]


def by_words(question: str, passages: Sequence[Passage]) -> list[Passage]:
    """Rank the passages that contain words of the question (BM25). Rare words count more."""
    counts = [Counter(terms(f"{p.section} {p.text}")) for p in passages]
    lengths = [count.total() for count in counts]
    average = sum(lengths) / len(lengths) if lengths else 0
    scores = [0.0] * len(passages)
    for word in set(terms(question)):
        containing = sum(word in count for count in counts)
        weight = math.log(1 + (len(passages) - containing + 0.5) / (containing + 0.5))
        for index, count in enumerate(counts):
            if times := count[word]:
                held_back = REPEATS * (1 - LENGTH + LENGTH * lengths[index] / average)
                scores[index] += weight * times * (REPEATS + 1) / (times + held_back)
    found = [(score, p) for score, p in zip(scores, passages, strict=True) if score > 0]
    return [p for _, p in sorted(found, key=lambda pair: (-pair[0], pair[1].id))]


def combine(*rankings: Sequence[Passage], limit: int) -> list[Passage]:
    """Join rankings by the place of a passage in each (reciprocal rank fusion)."""
    scores: defaultdict[str, float] = defaultdict(float)
    passages = {}
    for ranking in rankings:
        for place, passage in enumerate(ranking, start=1):
            scores[passage.id] += 1 / (SMOOTHING + place)
            passages[passage.id] = passage
    order = sorted(passages, key=lambda key: (-scores[key], key))
    return [passages[key] for key in order[:limit]]


def search(
    store: Store, llm: LLM, question: str, company: Company, years: Sequence[int], limit: int = 20
) -> list[Passage]:
    """Search the reports of one company for these years."""
    (vector,) = llm.embed([question])
    by_meaning = store.search(company, years, vector, limit=None)
    return combine(by_meaning, by_words(question, by_meaning), limit=limit)
