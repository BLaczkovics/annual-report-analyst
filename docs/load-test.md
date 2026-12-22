# Load test: how fast are the answers, and what limits them?

**Half of all questions are answered in 2.6 seconds, the ones about the text in 16 to 24.** Almost all of the time is the language model writing. The model works on one request at a time, so with four people asking at once the work on a question stays the same and the waiting is added: the median goes from 2.6 to 22.3 seconds. All 300 answers came without an error.

Measured on 22 December 2026, commit `8cb4eae`, with the settings of the [evaluation](evaluation.md): `qwen3:8b` and `bge-m3` in Ollama with one slot, reranker on the processor, NVIDIA RTX 3060 with 12 GB, Intel i5-13500. [All tables](evidence/AC-12/tables.md) · [raw results](../evaluation/results/load/) · [how to repeat it](user-guide.md#test-the-speed)

## What was asked

200 different questions from templates over company, year, line and topic: 40 figures, 30 ratios, 30 changes, 20 calculations, 20 changes with their reason, 50 explanations and 10 that the reports cannot answer. The kinds are mixed evenly. Three other questions warm the system up and do not count.

The first 50 were asked again, two and four at a time. With 50 questions, p99 is simply the slowest one, and p95 the third slowest.

## Several people at once

| At once | Questions | Errors | p50 s | p95 s | p99 s | Longest s | Answers a minute |
|--:|--:|--:|--:|--:|--:|--:|--:|
| 1 | 200 | 0 | 2.6 | 25.6 | 28.5 | 31.1 | 7.0 |
| 2 | 50 | 0 | 10.4 | 41.5 | 46.1 | 46.1 | 7.3 |
| 4 | 50 | 0 | 22.3 | 63.2 | 73.8 | 73.8 | 7.7 |

The same 50 questions at every level:

| At once | p50 s | Longest s | Waiting for the model, median s | Work, median s | Answers a minute | Graphics card in use | Its memory, at most |
|--:|--:|--:|--:|--:|--:|--:|--:|
| 1 | 2.6 | 27.6 | 0.4 | 2.4 | 6.7 | 81% | 7,860 MiB |
| 2 | 10.4 | 46.1 | 6.1 | 2.4 | 7.3 | 87% | 7,855 MiB |
| 4 | 22.3 | 73.8 | 19.8 | 2.4 | 7.7 | 90% | 7,854 MiB |

- **Four at once give 14% more answers a minute, not four times as many.** The gain probably comes from steps that do not need the model, such as the reranker. They now overlap with the work of the model for others.
- **A simple question suffers most.** A figure takes 2.0 s alone. With four at once its median is 13.2 s, because it waits behind the explanations of others.
- **The waiting when nobody else asks**, about 0.1 s a call, is Ollama's own preparation. It reports it in its total, but not as loading, reading or writing.
- Use and memory of the card are for the whole card, one sample a second. The card use at level 1 is over all 200 questions.

## Where the time goes

One question at a time, all 200:

| Step | Questions with it | p50 s | p95 s | p99 s | Share of all time |
|---|--:|--:|--:|--:|--:|
| plan | 200 | 1.3 | 2.7 | 3.9 | 18% |
| rewrite the search | 72 | 0.6 | 0.7 | 1.5 | 3% |
| retrieve | 72 | 0.2 | 0.3 | 0.6 | 1% |
| rerank | 72 | 1.9 | 2.7 | 3.6 | 8% |
| grade the passages | 72 | 4.4 | 5.5 | 9.3 | 19% |
| write the answer | 192 | 1.0 | 17.8 | 20.3 | 50% |
| figures, calculations, checks | 192 | below 0.1 | 0.2 | 0.3 | below 1% |

| Call to the model | Calls | First token after s | Tokens read | Reading s | Tokens written | Writing s | Share of all time |
|---|--:|--:|--:|--:|--:|--:|--:|
| Quotes and sentences from the passages | 104 | 0.91 | 2,142 | 0.75 | 306 | 5.84 | 42% |
| A verdict on each of 12 passages | 74 | 2.01 | 3,492 | 1.99 | 120 | 2.36 | 19% |
| The plan | 200 | 0.12 | 1,685 | 0.04 | 60 | 1.10 | 14% |
| Which figures and statements answer | 122 | 0.25 | 230 | 0.15 | 31 | 0.56 | 5% |
| The queries of a search | 74 | 0.19 | 131 | 0.09 | 24 | 0.42 | 2% |
| The lines of a calculation | 20 | 0.23 | 2,227 | 0.03 | 74 | 1.40 | 2% |

- **The model writes for 70% of the time and reads for 16%.** It writes 53 tokens a second.
- **The plan is quick to read**, because all plans begin with the same words, which the model reads only once.
- **34 of the 72 questions with a search needed a second draft**, because the checks rejected a sentence of the first. Reading the passages again for it took 221 of 1,709 seconds, 13%.

| Kind of question | Questions | p50 s | p95 s | Longest s |
|---|--:|--:|--:|--:|
| Figure | 40 | 2.0 | 2.2 | 2.3 |
| Ratio | 30 | 2.0 | 2.2 | 2.3 |
| Change | 30 | 2.6 | 2.9 | 3.0 |
| Calculation | 20 | 2.8 | 4.8 | 4.8 |
| Explanation | 50 | 16.3 | 27.6 | 30.0 |
| Change and its reason | 20 | 24.1 | 28.5 | 31.1 |
| Not in the reports | 10 | 0.8 | 15.7 | 15.7 |

## What to keep in mind

- **The median depends on the mix.** Half of these questions ask for a figure, a ratio or a change. The 20 questions of the evaluation are mostly about the text, so their median is 21 seconds.
- **The answers were not scored here.** With others at the same time, 5 and 4 of 50 were worded differently from the answer alone, all of them explanations. The settings are the same, and small differences like this also occur between runs of the same question.
- **"Write a poem about MOL" takes 15 seconds.** It is not refused at once, but searched for in the report, and then the app says that it found nothing.
- The time until the page shows an answer in the browser is not included.
