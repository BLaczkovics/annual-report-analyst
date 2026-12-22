# Load test: how fast are the answers, and what limits them?

**Half of all questions are answered in 2.6 seconds, the ones about the text in 16 to 24.** Almost all of the time is the language model writing. The model works on one request at a time, so with four people asking at once the work on a question stays the same and the waiting is added: the median goes from 2.6 to 22.3 seconds. All 300 answers came without an error.

**One change was made because of this.** On a graphics card, the model now works on two requests at once. With two people the median falls from 10.4 to 3.5 seconds, with four from 22.3 to 13.1. For one person alone nothing gets faster: [what was changed](#what-was-changed).

First measured on 22 December 2026, commit `8cb4eae`, with the settings of the [evaluation](evaluation.md): `qwen3:8b` and `bge-m3` in Ollama with one slot (a slot works on one request), reranker on the processor, NVIDIA RTX 3060 with 12 GB, Intel i5-13500. [All tables](evidence/AC-12/tables.md) · [raw results](../evaluation/results/load/) · [how to repeat it](user-guide.md#test-the-speed)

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

## The bottleneck

**One language model that writes 53 tokens a second, one request at a time.** The numbers say so in three ways:

1. Writing takes 70% of the time of an answer. Everything that is not the model takes about 10%, most of it the reranker.
2. With more people, the work on a question does not change, only the waiting for the model does: 0.4, 6.1 and 19.8 seconds.
3. If it is the single slot that short questions wait for, a second slot must shorten the waiting, even though each request is then written more slowly. That was tested.

## What was changed

**Two slots instead of one** on a graphics card (`OLLAMA_NUM_PARALLEL` in `docker-compose.gpu.yml`). Nothing else changed: same prompts, same rules, same models. The same 50 questions, commit `8bb8346` ([table](evidence/AC-12-two-slots/before-and-after.md)):

| At once | p50 s | p95 s | Longest s | Waiting for the model, median s | Work, median s | Answers a minute | Memory of the card, at most |
|--:|--:|--:|--:|--:|--:|--:|--:|
| 1 | 2.6 → 2.6 | 27.0 → 25.4 | 27.6 → 27.0 | 0.4 → 0.3 | 2.4 → 2.4 | 6.7 → 6.8 | 7.9 → 9.0 GB |
| 2 | 10.4 → 3.5 | 41.5 → 37.9 | 46.1 → 41.1 | 6.1 → 0.3 | 2.4 → 3.3 | 7.3 → 9.9 | 7.9 → 9.9 GB |
| 4 | 22.3 → 13.1 | 63.2 → 51.8 | 73.8 → 65.7 | 19.8 → 9.5 | 2.4 → 4.0 | 7.7 → 10.2 | 7.9 → 10.0 GB |

- **The explanation holds.** The waiting falls, the work on each question gets slower, and there are about a third more answers a minute.
- **Short questions gain most.** With two at once a figure takes 2.4 seconds instead of 8.9, because it no longer waits behind an explanation. An explanation takes 22.4 instead of 26.8.
- **Alone, nothing changes.** Whoever asks alone still waits about 16 to 20 seconds for an explanation.
- **A card with less than 12 GB** should keep one slot: write `OLLAMA_NUM_PARALLEL=1` into `.env`. Without a graphics card there is only one anyway.

**Four slots were not taken.** On 16 recorded requests from four threads, two slots gave 17% more a minute and four gave 31%. But four need 10.4 GB before the model for the search is loaded, which leaves too little of 12 GB.

### Quality after the change

The [20 questions of the evaluation](evaluation.md) were asked again with two slots, three runs, one question at a time ([answers](../evaluation/results/two-slots/)):

| | Possible | App, one slot | App, two slots | Plain RAG, one slot | Plain RAG, two slots |
|---|--:|--:|--:|--:|--:|
| Figures right, with a page that proves them | 49 | 21 to 23 | 24 | 16 | 15 |
| Points for the explanation, by hand | 40 | 15 to 16 | 16 to 17 | 7 | 10 |
| Questions fully right in all three runs | 20 | 5 | 5 | 3 | 3 |
| Questions with a false statement about the reports | 20 | 5 | 5 | 9 | 9 |
| Seconds for an answer, median | | 21.1 | 22.1 | 3.9 | 4.0 |

[The scores](evidence/AC-12-quality/scores.md), also with `python -m evaluation.score two-slots`.

**No sign that the quality moved.** Plain RAG gained most, 3 points, although nothing was changed in it. So the point more for the app says nothing either.

**How it was scored.** 25 of the 42 different answers have a text that was scored before, and keep their points. The other 17 were scored by the same person, from a sheet that hid the systems. The person already knew the total that three judges, runs of a larger language model, had given the app, but not their points for any answer. Person and judges agree on 15 of the 17.

**The most common false statement of the app is a right figure for the wrong thing**, such as one part given as the whole. The app's five are questions 1, 2, 6, 15 and 18, on 21 December 1, 6, 13, 15 and 18. They were checked against the pages by hand, so they are not in the scores by code. New for the app is question 2: it gives a fall of 5.2 billion as that of MVM's power generation, but this is flexible electricity and heat generation only (p. 229). The division fell by 13.4 billion (p. 226). Question 13 no longer has one. Plain RAG gives MOL's EBITDA of 2024, 1,091.3 billion, as that of 2025.

**Most of the new texts do not come from the second slot.** In 8 questions, the app wrote something else than on 21 December. Asked once more with one slot, 5 of the 8 gave the text of the two slots, 2 the old one and 1 a third. So the answer to a question depends on what the server handled before, also at temperature 0 with a fixed seed.

## What was tried or looked at, and not done

| Idea | What it would save | Why not |
|---|---|---|
| Shorter names for the verdicts on passages | 0.7 s of 2.4 s for each search | On 18 recorded searches, 36 of 216 verdicts changed, and 11 of 62 passages that answer were lost |
| No second draft | up to 13% of all time | In 6 of 9 recorded questions the second draft added a correct sentence that the reader sees |
| Reranker reads each passage alone | about 0.9 s a search | The order of the passages changes, so every answer about the text would have to be scored again. On the [list of improvements](improvements.md), number 22 |
| **The model names a sentence by its number, and code copies the quote** | about 2 of 16 s for an explanation | The best next step for one person alone: 41% of what the model writes in its slowest call is copied quotes. It changes every answer about the text, so all have to be scored again. Number 21 |

## What to keep in mind

- **The median depends on the mix.** Half of these questions ask for a figure, a ratio or a change. The 20 questions of the evaluation are mostly about the text, so their median is 21 seconds.
- **The answers were not scored here.** With others at the same time, 5 and 4 of 50 were worded differently from the answer alone, all of them about the text. Between two runs alone it was 6 of 50.
- **"Write a poem about MOL" takes 15 seconds.** It is not refused at once, but searched for in the report, and then the app says that it found nothing.
- **No question here is about both companies.** Such questions are among the slowest if they search the text: the two in the evaluation took 32 to 41 seconds.
- The time until the page shows an answer in the browser is not included.
