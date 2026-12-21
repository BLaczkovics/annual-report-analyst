# Evaluation: how good are the answers, and is the agent worth its time?

**For figures from the statements, yes. For questions about the text, not yet.** Where the answer is in the statements, the app finds more than plain RAG and is as fast. Where it has to search the text, it takes about four times as long and finds hardly more. What the time buys there is caution: over all 20 questions, 2 answers of the app hold a false statement, and 10 of plain RAG.

**Neither system is good yet on questions this hard.** Fully right means every figure, a page that proves each, and full points for the explanation. The app reached that once, on question 14, which is no fair test (see [the limits](#what-this-does-not-show)). Plain RAG never did.

## What was compared

Twenty questions of an analyst, chosen by a rule and with the expected answers written from the PDFs before any of them was asked ([questions.yaml](../evaluation/questions.yaml)). Two systems answered each one three times:

- **The app** (agent): plans, looks figures up in the checked statements, calculates by code, searches the text, writes from quotes, and checks every sentence against its quote.
- **Plain RAG** (baseline): one search over all four reports, eight passages, one call of the model. It has the same models and the same text. The pages of the statements were added as text, because it has no table of figures and could not have answered from them otherwise.

Both were built and tried on other questions. All 120 answers come from commit `41ec559`, `qwen3:8b` and `bge-m3`, on an RTX 3060, with nothing else running. No model had to be loaded again during the runs.

## Results

The counts are for one run. All three runs gave the same.

| | Possible | App | Plain RAG |
|---|--:|--:|--:|
| Figures right | 49 | 19 | 14 |
| of these with a page that proves them | 49 | 19 | 14 |
| Points for the explanation, by hand | 40 | 13 | 11 |
| Questions fully right | 20 | 1 | 0 |
| Questions with a false statement about the reports | 20 | 2 | 10 |
| Seconds for an answer, median | | 12.6 | 3.6 |
| Seconds for an answer, longest | | 24.6 | 11.0 |

**Where the difference comes from.** Four questions (1, 3, 9 and 14) were answered from the statements alone. There the app has 7 of 12 figures and plain RAG 3, and the app is as fast: 2 to 4 seconds. On all other questions the app has 12 of 37 and plain RAG 11, and the app needs about 14 seconds where it searches.

**False statements.** A wrong figure with a page beside it is worse than no answer. Plain RAG gave an interest cover of 2.5 with a page that has no such number (it is 33), and a net debt to EBITDA of 14.9%, which is another ratio. The app made two such statements, both about where something belongs and neither about a figure. This count was not planned before the answers were read. Each statement was then checked in the PDF. Question 1 is not in it: the app calls debt minus cash "MOL's net debt" and says below that MOL's own also subtracts securities. Whoever counts that as false gets 3 for the app.

**By kind of question**

| | Figures, app | Figures, plain RAG | Points, app | Points, plain RAG |
|---|--:|--:|--:|--:|
| Number | 2 of 14 | 1 of 14 | 2 of 10 | 2 of 10 |
| Comparison or ratio | 7 of 15 | 3 of 15 | 5 of 10 | 2 of 10 |
| Reasons | 4 of 7 | 2 of 7 | 3 of 8 | 2 of 8 |
| Numbers and reasons | 3 of 10 | 5 of 10 | 0 of 6 | 3 of 6 |
| Probably not in the reports | 3 of 3 | 3 of 3 | 3 of 6 | 2 of 6 |

Plain RAG is better on numbers and reasons together. It read MVM's EBITDA by division from one table, which the app did not find.

## Explanations, scored by hand

One person scored the 41 different answers against the rubric of each question, from a sheet that did not say which system wrote what. Every point has its reason in [points.yaml](../evaluation/results/points.yaml).

As a cross-check, a larger language model that wrote none of the answers scored the same sheet three times. Its points do not count.

| | App | Plain RAG |
|---|--:|--:|
| By hand, these count | 13 | 11 |
| Cross-check, the middle of three | 14 | 8 |

The two agree on 32 of 41 answers. They differ on questions 1, 3, 7, 9, 14 and 16 for the app, and on 2, 7 and 13 for plain RAG. Both put the app ahead, but a lead of 2 points in 40 is small beside 9 answers on which they disagree. **The explanations show no clear winner.**

## Why answers failed

Each failure with its cause is in [failures.yaml](../evaluation/results/failures.yaml), the steps that led to every answer in [answers.jsonl](../evaluation/results/answers.jsonl). An answer can have several causes.

| Cause | App | Plain RAG |
|---|--:|--:|
| The passage was not among the eight found | 10 | 16 |
| Found and quoted, then judged not to answer the question, and dropped by code | 6 | 0 |
| The model left out, misread or invented something | 6 | 12 |
| A check removed a sentence | 3 | 0 |
| The plan asked for the wrong thing or too little | 4 | 0 |
| Own definition, or unlike lines compared | 2 | 0 |
| Left out by design | 4 | 0 |
| On a page the app does not read | 1 | 1 |

## Checking time

Not measured yet. A person will check ten figures against the PDF, five with the links and pictures of the app and five with the PDF alone.

## Conclusions

**What the app does reliably**

- **Figures and ratios from the statements**, with the right page, in 2 to 4 seconds. Question 1 shows the limit: it used its own definition of net debt, not MOL's.
- **It rather says nothing than something false.** Its two false statements are about where something belongs, none is about an amount.

**What it does not do reliably**

- **Find the right passage.** On 10 of 20 questions, a passage that was needed did not come among the eight. Tables suffer most, and passages that use other words than the question, such as *unused* for *undrawn*.
- **Say what it did find.** On 6 questions it had quoted passages, judged that they did not answer the question, and then showed only their page numbers.
- **Explain.** It has 13 of 40 points.

**Is the agent worth its time?** For figures and ratios, yes: more of them right, and no slower. For the text, only for a reader to whom a wrong statement costs more than a missing one. That is true of the main user, a credit analyst. But 14 seconds for an answer that is often incomplete is not good enough.

**What should change next**

1. Show the quotes that were found, also when they answer only a part. This touches 6 questions and is a small change.
2. Rank tables better, and search with the words the reports use. This touches the most questions and takes longer.
3. Read "both years" as both years, and show the inputs of a ratio.

## What this does not show

- **Three runs are no measure of chance.** Both systems use temperature 0 and a fixed seed, so they gave the same scores each time, and only one answer changed its words. How much another seed would change was not measured.
- **Twenty questions show kinds of errors, not a rate.** One question more or less is 5 percentage points.
- **Question 14 is no fair test.** The app got its own line for it after an earlier run of the planner had shown the gap. Without it, the app has 15 of 45 figures and plain RAG 11.
- **One person scored the explanations, and knows the project.** The sheet hid the systems, but the app's style can give it away. The totals for figures, false statements and the cross-check were known to the person before the points were handed in.
- **The scoring by code is generous.** It accepts an amount without the word million, as in all three amounts of plain RAG in question 14, and does not see a figure that is right but stands for something else.
- **Eight passages for both.** Plain RAG searches all reports at once, as such systems do. For some questions about one company, most passages came from the other.
