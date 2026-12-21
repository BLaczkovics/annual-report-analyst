"""What the language model is told while searching. A change here needs new recordings."""

from collections.abc import Sequence

from analyst.types import Passage

REWRITE = """\
You write queries for a search in the annual reports of {company} for {years}. The search finds \
passages by meaning and by exact words.

Question: {question}

These queries found nothing that answers it: {queries}

Write one to three other queries. Each has three to eight words that would stand in the heading or \
the text of a passage that answers the question. Use other words than before: the terms of \
accounting standards, or the name of the note or chapter where an annual report says this. Leave \
out the company and the year."""

FIRST = """\
You write queries for a search in the annual reports of {company} for {years}. The search finds \
passages by meaning and by exact words.

Question: {question}

Write three queries. Each has three to eight words that would stand in the heading or the text of \
a passage that answers the question. People ask in everyday words, so use the terms of accounting \
standards and the name of the note, table or chapter where an annual report says this. Leave out \
the company and the year."""

GRADE = """\
Question: {question}
To look for: {topic}

Passages from the annual reports of {company}:

{passages}

Give a verdict for every passage:
- "answers": it states a fact, figure, name, rule or reason that the question asks for
- "same subject": it is about the same matter, but states nothing that is asked for
- "unrelated": it is about something else, even if it uses the same words

It is possible that no passage answers.

The question was: {question}"""


def rewrite(
    question: str, company: str, years: Sequence[int], earlier: Sequence[Sequence[str]]
) -> str:
    form = REWRITE if earlier else FIRST
    return form.format(
        question=question,
        company=company,
        years=" and ".join(map(str, years)),
        queries="; ".join(f'"{query}"' for queries in earlier for query in queries),
    )


def grade(question: str, topic: str, company: str, passages: Sequence[Passage]) -> str:
    texts = [
        f"[{number}] {p.report}, {p.section}\n{p.text}"
        for number, p in enumerate(passages, start=1)
    ]
    return GRADE.format(
        question=question, topic=topic, company=company, passages="\n\n".join(texts)
    )
