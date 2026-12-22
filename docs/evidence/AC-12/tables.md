| At once | Queries | Errors | p50 s | p95 s | p99 s | Longest s | Queries a minute |
|---|---|---|---|---|---|---|---|
| 1 | 200 | 0 | 2.6 | 25.6 | 28.5 | 31.1 | 7.0 |
| 2 | 50 | 0 | 10.4 | 41.5 | 46.1 | 46.1 | 7.3 |
| 4 | 50 | 0 | 22.3 | 63.2 | 73.8 | 73.8 | 7.7 |

**Waiting and work, the same 50 queries at every level**

| At once | p50 s | Longest s | Waiting for the model, median s | Work, median s |
|---|---|---|---|---|
| 1 | 2.6 | 27.6 | 0.4 | 2.4 |
| 2 | 10.4 | 46.1 | 6.1 | 2.4 |
| 4 | 22.3 | 73.8 | 19.8 | 2.4 |

| At once | Graphics card in use | Its memory, at most |
|---|---|---|
| 1 | 81% | 7,860 MiB |
| 2 | 87% | 7,855 MiB |
| 4 | 90% | 7,854 MiB |

**By step, 1 at once** (all runs of a step in one query together)

| Step | Queries | p50 s | p95 s | p99 s | Longest s | Share of all time | Of it waiting |
|---|---|---|---|---|---|---|---|
| plan | 200 | 1.3 | 2.7 | 3.9 | 4.0 | 18% | 2% |
| rewrite | 72 | 0.6 | 0.7 | 1.5 | 1.5 | 3% | 0% |
| retrieve | 72 | 0.2 | 0.3 | 0.6 | 0.6 | 1% | 0% |
| rerank | 72 | 1.9 | 2.7 | 3.6 | 3.6 | 8% | 0% |
| grade | 72 | 4.4 | 5.5 | 9.3 | 9.3 | 19% | 0% |
| synthesise | 192 | 1.0 | 17.8 | 20.3 | 20.3 | 50% | 2% |
| verify | 192 | 0.0 | 0.0 | 0.1 | 0.1 | 0% | 0% |
| facts | 140 | 0.0 | 0.0 | 0.0 | 0.1 | 0% | 0% |
| calculate | 100 | 0.0 | 0.2 | 0.3 | 0.3 | 0% | 0% |

**By step, 2 at once** (all runs of a step in one query together)

| Step | Queries | p50 s | p95 s | p99 s | Longest s | Share of all time | Of it waiting |
|---|---|---|---|---|---|---|---|
| plan | 50 | 2.6 | 8.6 | 10.9 | 10.9 | 24% | 16% |
| rewrite | 19 | 1.5 | 11.1 | 11.1 | 11.1 | 5% | 4% |
| retrieve | 19 | 0.3 | 0.6 | 0.6 | 0.6 | 1% | 0% |
| rerank | 19 | 2.1 | 4.7 | 4.7 | 4.7 | 5% | 0% |
| grade | 19 | 5.4 | 21.7 | 21.7 | 21.7 | 16% | 5% |
| synthesise | 49 | 4.6 | 25.1 | 30.5 | 30.5 | 48% | 21% |
| verify | 49 | 0.0 | 0.0 | 0.1 | 0.1 | 0% | 0% |
| facts | 35 | 0.0 | 0.0 | 0.1 | 0.1 | 0% | 0% |
| calculate | 25 | 0.1 | 0.2 | 0.6 | 0.6 | 0% | 0% |

**By step, 4 at once** (all runs of a step in one query together)

| Step | Queries | p50 s | p95 s | p99 s | Longest s | Share of all time | Of it waiting |
|---|---|---|---|---|---|---|---|
| plan | 50 | 7.1 | 16.6 | 22.2 | 22.2 | 26% | 22% |
| rewrite | 19 | 8.2 | 25.8 | 25.8 | 25.8 | 11% | 11% |
| retrieve | 19 | 0.3 | 0.5 | 0.5 | 0.5 | 0% | 0% |
| rerank | 19 | 2.2 | 3.6 | 3.6 | 3.6 | 3% | 0% |
| grade | 19 | 12.3 | 32.3 | 32.3 | 32.3 | 16% | 10% |
| synthesise | 49 | 11.5 | 33.1 | 38.5 | 38.5 | 43% | 29% |
| verify | 49 | 0.0 | 0.0 | 0.1 | 0.1 | 0% | 0% |
| facts | 35 | 0.0 | 0.0 | 0.1 | 0.1 | 0% | 0% |
| calculate | 25 | 0.1 | 0.2 | 0.3 | 0.3 | 0% | 0% |

**By call to the model, 1 at once** (medians)

| Step | It writes | Calls | First token after s | Tokens read | Reading s | Tokens written | Writing s | Share of all time |
|---|---|---|---|---|---|---|---|---|
| plan | the plan | 200 | 0.12 | 1,685 | 0.04 | 60 | 1.10 | 14% |
| rewrite | the queries of a search | 74 | 0.19 | 131 | 0.09 | 24 | 0.42 | 2% |
| grade | a verdict on each passage | 74 | 2.01 | 3,492 | 1.99 | 120 | 2.36 | 19% |
| synthesise | quotes and sentences from the passages | 104 | 0.91 | 2,142 | 0.75 | 306 | 5.84 | 42% |
| synthesise | which figures and statements answer | 122 | 0.25 | 230 | 0.15 | 31 | 0.56 | 5% |
| plan | the lines of a calculation | 20 | 0.23 | 2,227 | 0.03 | 74 | 1.40 | 2% |

**By call to the model, 2 at once** (medians)

| Step | It writes | Calls | First token after s | Tokens read | Reading s | Tokens written | Writing s | Share of all time |
|---|---|---|---|---|---|---|---|---|
| plan | the plan | 50 | 1.24 | 1,685 | 0.04 | 60 | 1.12 | 8% |
| rewrite | the queries of a search | 20 | 0.93 | 131 | 0.09 | 25 | 0.43 | 1% |
| grade | a verdict on each passage | 20 | 3.01 | 3,367 | 1.86 | 119 | 2.35 | 11% |
| synthesise | quotes and sentences from the passages | 27 | 2.48 | 2,216 | 0.72 | 313 | 6.04 | 24% |
| synthesise | which figures and statements answer | 31 | 1.47 | 230 | 0.16 | 31 | 0.57 | 3% |
| plan | the lines of a calculation | 5 | 0.91 | 2,226 | 0.04 | 74 | 1.41 | 1% |

**By call to the model, 4 at once** (medians)

| Step | It writes | Calls | First token after s | Tokens read | Reading s | Tokens written | Writing s | Share of all time |
|---|---|---|---|---|---|---|---|---|
| plan | the plan | 50 | 5.70 | 1,685 | 0.04 | 60 | 1.11 | 4% |
| rewrite | the queries of a search | 20 | 7.75 | 131 | 0.09 | 25 | 0.42 | 1% |
| grade | a verdict on each passage | 20 | 9.98 | 3,367 | 1.87 | 119 | 2.35 | 6% |
| synthesise | quotes and sentences from the passages | 26 | 7.49 | 2,216 | 0.72 | 313 | 6.04 | 12% |
| synthesise | which figures and statements answer | 31 | 8.02 | 230 | 0.16 | 31 | 0.58 | 2% |
| plan | the lines of a calculation | 5 | 4.84 | 2,226 | 0.03 | 74 | 1.39 | 1% |

**By kind of question, 1 at once**

| Kind | Queries | p50 s | p95 s | p99 s | Longest s |
|---|---|---|---|---|---|
| figure | 40 | 2.0 | 2.2 | 2.3 | 2.3 |
| ratio | 30 | 2.0 | 2.2 | 2.3 | 2.3 |
| change | 30 | 2.6 | 2.9 | 3.0 | 3.0 |
| calculation | 20 | 2.8 | 4.8 | 4.8 | 4.8 |
| change and reason | 20 | 24.1 | 28.5 | 31.1 | 31.1 |
| explanation | 50 | 16.3 | 27.6 | 30.0 | 30.0 |
| outside | 10 | 0.8 | 15.7 | 15.7 | 15.7 |

**By kind of question, 2 at once**

| Kind | Queries | p50 s | p95 s | p99 s | Longest s |
|---|---|---|---|---|---|
| figure | 10 | 8.9 | 12.9 | 12.9 | 12.9 |
| ratio | 7 | 7.6 | 15.4 | 15.4 | 15.4 |
| change | 8 | 4.3 | 8.6 | 8.6 | 8.6 |
| calculation | 5 | 4.6 | 10.9 | 10.9 | 10.9 |
| change and reason | 5 | 38.1 | 44.6 | 44.6 | 44.6 |
| explanation | 13 | 26.8 | 46.1 | 46.1 | 46.1 |
| outside | 2 | 1.7 | 39.9 | 39.9 | 39.9 |

**By kind of question, 4 at once**

| Kind | Queries | p50 s | p95 s | p99 s | Longest s |
|---|---|---|---|---|---|
| figure | 10 | 13.2 | 28.0 | 28.0 | 28.0 |
| ratio | 7 | 21.7 | 33.8 | 33.8 | 33.8 |
| change | 8 | 12.0 | 27.5 | 27.5 | 27.5 |
| calculation | 5 | 16.1 | 23.9 | 23.9 | 23.9 |
| change and reason | 5 | 53.1 | 63.2 | 63.2 | 63.2 |
| explanation | 13 | 47.1 | 73.8 | 73.8 | 73.8 |
| outside | 2 | 8.2 | 69.3 | 69.3 | 69.3 |

At 2 at once, 45 of 50 answers are word for word those of one at a time.
At 4 at once, 46 of 50 answers are word for word those of one at a time.

