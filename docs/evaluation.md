# Evaluation: how good are the answers, and is the agent worth its time?

**For what the statements can answer, the agent is worth its time. For what has to be searched in the text, not yet** ([conclusions](#conclusions-now)).

After a first evaluation, the app was changed and evaluated again. The changes made it better at calculations it was not built for, not at these 20 questions, and they made it slower. The app now has 21 to 23 of 49 figures instead of 19, and 15 to 16 points instead of 13. Plain RAG, whose only change was the removal of six empty passages, moved by as much: 2 figures more, 4 points fewer. So 20 questions cannot tell this gain from chance. The answers take 21 seconds instead of 12.6. A passage that was not found was the most frequent cause and now touches 8 questions instead of 10. Now the most frequent one is that the model left out, misread or invented something: 13 questions instead of 6. The app made 5 false statements instead of 3.

Of 20 calculations that nobody had prepared it for, it now gets 13 right, and 2 before ([proof](evidence/T26-sums/sums.md)). These are not among the 20 questions below.

## The second evaluation, after the changes

Same questions, same rules, three runs of each system on 21 December, commit `bebb3a8`. The first evaluation is kept [below](#the-first-evaluation) and in [results/first](../evaluation/results/first/). `python -m evaluation.score` prints both, and [the scores](evidence/AC-11/scores.md) list every question.

| | Possible | App, first | App, now | Plain RAG, first | Plain RAG, now |
|---|--:|--:|--:|--:|--:|
| Figures right, with a page that proves them | 49 | 19 | 21 to 23 | 14 | 16 |
| Points for the explanation, by hand | 40 | 13 | 15 to 16 | 11 | 7 |
| Questions fully right in all three runs | 20 | 5 | 5 | 3 | 3 |
| Questions with a false statement about the reports | 20 | 3 | 5 | 10 | 9 |
| Seconds for an answer, median | | 12.6 | 21.1 | 3.6 | 3.9 |
| Seconds for an answer, longest | | 24.6 | 38.2 | 11.0 | 13.0 |

**What got better.** Question 3 now has both years and the inputs: 4 figures instead of 2. Interest cover (9) has both inputs and a point. For MVM's cash and facilities (12), the cash is given and the facilities are kept apart. Three answers about the text got a point more (7, 11, 17). In 11, the possible penalty under the gas contracts, found and dropped the first time, is now quoted, because the app shows what it found also when it answers only a part.

**What got worse.** Three new false statements, each from a passage the model now had and misread. In question 6, one run calls the Rijeka upgrade growth-related, which the report does not say. In question 15, the change against 2024 is given as the effect of working capital in 2025, the trap of this question. In question 13, one run says that the bridge goes to EBITDA, where it goes to operating profit. Questions 3 and 4 lost a point each, and 16 a figure. Question 3 has all its inputs now, but still does not say that MOL publishes a ratio of its own, 0.74 and 0.47. Questions 6 and 10 now differ between runs.

**Why it is slower.** The search writes queries with the model for each company, and the model judges 12 passages instead of 8. The model writes about 40% more. On single searches this cost 2 seconds. In whole answers it is 8. What limits the speed is in the [load test](load-test.md).

**Why answers failed**, by the number of questions a cause touches ([failures.yaml](../evaluation/results/failures.yaml))

| Cause | App, first | App, now | Plain RAG, first | Plain RAG, now |
|---|--:|--:|--:|--:|
| The passage was not among those judged or sent | 10 | 8 | 16 | 16 |
| Found, judged not to answer, and dropped by code | 6 | 2 | 0 | 0 |
| The model left out, misread or invented something | 6 | 13 | 12 | 16 |
| A check removed a sentence | 4 | 3 | 0 | 0 |
| The plan asked for the wrong thing or too little | 5 | 4 | 0 | 0 |
| Own definition, or unlike lines compared | 2 | 3 | 0 | 0 |
| Left out by design | 4 | 6 | 0 | 0 |
| On a page the app does not read | 1 | 1 | 1 | 1 |

What was dropped before now reaches the model. So the cause moved from "dropped" to "the model left out or misread". The search is better on everyday words ([design.md](../design.md), 12 instead of 10 of 14 unseen searches), but tables are still a problem: the table by segment was missed again, and the maturity table was found, but its amounts were left out.

**Points.** The same person scored the 36 changed answers from a sheet that hid the systems. The 7 unchanged answers kept their points. One answer that was nearly the same as in the first round got 0 again, to match. The cross-check by three judges agrees on 39 of 43 different answers, against 32 of 41 the first time.

**The ranges are too narrow.** Three runs in the same order repeat each other. A day later, 8 of the 20 questions got a different text, with 24 figures and 16 to 17 points. Plain RAG, in which nothing had been changed, had 10 points instead of 7 ([load test](load-test.md#quality-after-the-change)). So a difference of up to three points or figures means nothing.

**This evaluation is not blind.** Questions 3, 12 and 15 had shown failures in the first one, and rules were changed after that. They were changed for all questions and tested with others, but whoever changed them had seen these three. The first evaluation and the unseen sets of [calculations](evidence/T26-sums/sums.md) and [searches](evidence/T26-search/searches.md) are blind.

**The comparison became less equal.** The app's model now judges up to 12 passages for each company and search, 8 before. Plain RAG still gets 8 in all. A run of plain RAG with 12 would need new points by hand and was not made.

### Conclusions now

| | Possible | App | Plain RAG |
|---|--:|--:|--:|
| Figures of the 4 questions that the statements alone answer (1, 3, 9, 14) | 12 | 10 | 5 |
| Figures of the other 16 questions | 37 | 11 to 14 | 10 to 11 |

These are the lowest and highest of six runs on two days, 21 and 22 December.

- **For figures, ratios and comparisons from the statements: yes.** Twice as many figures, in 2 to 5 seconds, and each one with a page and its checks.
- **For questions about the text: not yet.** It finds hardly more, and takes about six times as long.
- **It makes fewer false statements**, in 5 questions against 9. That is still too many to use an answer from the text without opening the page.

**What should change next**

1. Speed: let the model name a sentence by its number instead of copying it as a quote ([load test](load-test.md#what-was-tried-or-looked-at-and-not-done)).
2. Tables: find a table by its rows, not only by its words. A passage that was not found touches 8 questions, and in about half of them it was a table.
3. Writing: a check that a figure from a passage stands for the same year and thing as in the sentence. Two of the five false statements are of this kind, and a third came a day later.

## The first evaluation


The first evaluation found this. **For figures from the statements, yes. For questions about the text, not yet.** On the four questions that the statements answer, the app finds more than plain RAG and is as fast. Where it has to search the text, it takes about four times as long and finds no more. What the time buys there is caution: on the other 16 questions, 2 answers of the app hold a false statement, and 7 of plain RAG.

**Neither system is good yet on questions this hard.** Of 20 answers, 5 of the app are fully right and 3 of plain RAG. All but one of these rightly say that the reports do not have the answer. The one that is left, question 14, is no fair test (see [the limits](#what-this-does-not-show)). So no answer with figures is fully right on a fair test.

### What was compared

Twenty questions that a language model wrote in the role of a credit analyst, without seeing the reports or the app, and chosen by a rule fixed beforehand. The expected answers were written from the PDFs before any question was asked ([questions.yaml](../evaluation/questions.yaml)). Two systems answered each one three times:

- **The app** (agent): plans, looks figures up in the checked statements, calculates by code, searches the text of each company, ranks the passages with a small third model, searches again if nothing fits, writes from quotes, and checks every sentence against its quote.
- **Plain RAG** (baseline): one search over all four reports, eight passages, one call of the model. It has the same language model, the same embeddings and the same text, but no reranker. The pages of the statements were added as text, because it has no table of figures and could not have answered from them otherwise.

The prompts of both were worked out on other questions. The planner of the app alone was run on these 20 twice before, on 18 and 19 December. The errors it showed were left in, except for question 14. All 120 answers come from commit `41ec559`, with `qwen3:8b`, `bge-m3` and, for the app, `ms-marco-minilm-l6`, on an RTX 3060 with nothing else running. No model had to be loaded again during the runs.

### Results

The counts are for one run. All three runs gave the same. Fully right means every figure, a page that proves each, and both points for the explanation. Where the reports do not have the answer, it is right to say so, which gives one point.

| | Possible | App | Plain RAG |
|---|--:|--:|--:|
| Figures right | 49 | 19 | 14 |
| of these with a page that proves them | 49 | 19 | 14 |
| Points for the explanation, by hand | 40 | 13 | 11 |
| Questions fully right | 20 | 5 | 3 |
| Questions with a false statement about the reports | 20 | 3 | 10 |
| Seconds for an answer, median | | 12.6 | 3.6 |
| Seconds for an answer, longest | | 24.6 | 11.0 |

**Where the difference comes from.** Four questions (1, 3, 9 and 14) were answered from the statements alone. There the app has 7 of 12 figures and plain RAG 3, and the app is as fast: 2 to 4 seconds. Without question 14 it is 3 of 8 against 0 of 8, on three questions. On all other questions the app has 12 of 37 and plain RAG 11, and the app needs about 14 seconds where it searches. Three of its 12 were looked up in the statements (questions 2 and 6), so its search of the text brought 9.

**False statements.** A wrong figure with a page beside it is worse than no answer. Plain RAG gave an interest cover of 2.5 with a page that has no such number (it is 33), and a net debt to EBITDA of 14.9%, which is another ratio. The app gave its own net debt as MOL's, and twice said something wrong about where an amount belongs. All of them are in [failures.yaml](../evaluation/results/first/failures.yaml). This count was not planned before the answers were read, and it was not blind: it was made with a language model that knew which system had answered. Each statement was checked in the PDF.

**By kind of question**

| | Figures, app | Figures, plain RAG | Points, app | Points, plain RAG |
|---|--:|--:|--:|--:|
| Number | 2 of 14 | 1 of 14 | 2 of 10 | 2 of 10 |
| Comparison or ratio | 7 of 15 | 3 of 15 | 5 of 10 | 2 of 10 |
| Reasons | 4 of 7 | 2 of 7 | 3 of 8 | 2 of 8 |
| Numbers and reasons | 3 of 10 | 5 of 10 | 0 of 6 | 3 of 6 |
| Probably not in the reports | 3 of 3 | 3 of 3 | 3 of 6 | 2 of 6 |

Plain RAG is better on numbers and reasons together. It read MVM's EBITDA by division from one table, which the app did not find.

### Explanations, scored by hand

One person scored the 41 different answers against the rubric of each question, from a sheet that did not say which system wrote what. Every point has its reason in [points.yaml](../evaluation/results/first/points.yaml).

As a cross-check, a larger language model that wrote none of the answers scored the same sheet three times. Its points do not count.

| | App | Plain RAG |
|---|--:|--:|
| By hand, these count | 13 | 11 |
| Cross-check, the middle of three | 14 | 8 |

The two agree on 32 of 41 answers. They differ on questions 1, 3, 7, 9, 14 and 16 for the app, and on 2, 7 and 13 for plain RAG. Both put the app ahead, but a lead of 2 points in 40 is small beside 9 answers on which they disagree. **The explanations show no clear winner.**

### Why answers failed

Each failure with its cause is in [failures.yaml](../evaluation/results/first/failures.yaml), the steps that led to every answer in [answers.jsonl](../evaluation/results/first/answers.jsonl). An answer can have several causes.

| Cause | App | Plain RAG |
|---|--:|--:|
| The passage was not among the eight found | 10 | 16 |
| Found and quoted, then judged not to answer the question, and dropped by code | 6 | 0 |
| The model left out, misread or invented something | 6 | 12 |
| A check removed a sentence | 4 | 0 |
| The plan asked for the wrong thing or too little | 5 | 0 |
| Own definition, or unlike lines compared | 2 | 0 |
| Left out by design, such as the inputs of a ratio | 4 | 0 |
| On a page the app does not read | 1 | 1 |

### Checking time

On 21 December 2026, one person, who is building the app, checked ten figures from the statements. All ten matched.

| | With the app, done first | With the PDF alone, done second |
|---|---|---|
| Given | the question, without the value | the line **with** the value |
| Way | type the question, compare the answer with the marked line in the picture | search for the number in the open PDF |
| Five figures | 128 seconds | 141 seconds |

**This does not show which way is faster, because the two parts were different jobs.** With the app, the person had to find the figure and then check it. With the PDF, the figure was given, and a number of six digits is almost a unique search word. That was a mistake in the design of the test, and the person who did it noticed it.

The 12 seconds between them prove nothing either. The first answer of the app took 11 seconds, because a model had to be loaded. In the PDF, one search showed nothing at first, and the line name on the task sheet was not the one MOL prints. Each of these could be as large as the difference. One figure was confirmed in a table by segment, not in the statement.

What it does show: whoever already has the number can check it in the PDF in about 28 seconds, and the app has no proven advantage there. How long it takes to find an unknown figure in the PDF was not timed, and neither were figures from the notes or the text.

**Second round.** Its rules were written down before any figure was drawn:

- **The same job for both ways.** The person gets a company, a statement and the name of a line as the report prints it, but no value and no page. The clock stops when the value and the page have been typed.
- **Nobody picks the figures.** [A script](../evaluation/timing.py) draws five lines from the 23 that both companies have for 2025. Left out are the lines of the first round and four others, each with its reason in the script. The number that decides the draw is named by the person after the script was finished. Each line is asked for both companies, once with the app and once in the PDF, in alternating order.
- **No second try.** After 90 seconds, a figure counts as not found. A figure that was started cannot be repeated. This is the last round, and both rounds stay in this report whatever comes out.
- **When a way is called quicker.** Only if it wins all five pairs and has no more errors than the other. Otherwise the result is *no clear difference*.
- **What it cannot show.** It is still one person who is building the app. The lines are ones the app has stored by name, which is its best case. The person has seen some of these pages before.

**Result of the second round: no clear difference.** The app was quicker in three pairs, the PDF in two. The same person did it on 21 December 2026, with the number 8 for the draw.

| Line | With the app | In the PDF alone |
|---|--:|--:|
| Non-current assets | 33.0 s (MOL) | 27.0 s (MVM) |
| Operating profit | 26.9 s (MVM) | 27.1 s (MOL) |
| Finance income | 28.3 s (MOL) | 26.9 s (MVM) |
| Income tax paid | 23.0 s (MVM) | 23.6 s (MOL) |
| Equity | 28.7 s (MOL) | not found, counts as 90 s (MVM) |
| Median | 28.3 s | 27.0 s |
| Right figures and pages | 5 of 5 | 4 of 5 |

- **For a line that is easy to search, the app saves no time.** In the first four pairs, the two ways took 111 and 105 seconds in all. The app answers in about 2 seconds. The rest is reading, typing and checking, which both ways need.
- **For a line that is hard to search, it may help.** The person could not find MVM's equity: *equity* and *balance sheet* had too many matches, 213 and 106 in the text of that PDF. This is one figure, not a proof. It was also made harder by the card, which said *balance sheet*, while MVM calls it *statement of financial position*.
- **The totals of all five, 140 and 195 seconds, would mislead.** The whole difference comes from the figure that was not found.

### Conclusions of the first evaluation

**What the app does reliably**

- **The figures it gives from the statements** are read and calculated correctly and carry the right page, in 2 to 4 seconds. It often gives too few: a year is missing in question 3, the inputs in question 9. In question 1 it used its own definition of net debt, not MOL's.
- **It does not make up an answer the reports do not have.** On all four such questions it said that it found none. This is weaker than it looks: it said the same on questions 7, 12 and 20, where the reports do have something.
- **It seldom says something false.** 17 of its 20 answers hold no false statement, against 10 of plain RAG.

**What it does not do reliably**

- **Find the right passage.** On 10 of the 15 questions for which it searched the text, a passage that was needed did not come among the eight. Tables suffer most, and passages that use other words than the question, such as *unused* for *undrawn*.
- **Say what it did find.** On 7 questions it had quoted passages, judged that they did not answer the question, and then showed only their page numbers. On 6 of them the passages held something useful.
- **Explain.** It has 13 of 40 points.

**Is the agent worth its time?** For figures and ratios that come from the three statements, yes: more of them right, and no slower. For everything that has to be searched in the text, figures included, only for a reader to whom a wrong statement costs more than a missing one. That is true of the main user, a credit analyst. But 14 seconds for an answer that is often incomplete is not good enough.

**Does it save a person time?** Not shown. For single figures from the statements, one person was about as fast with the PDF alone, in the round that can be compared. What the app adds there is the page and the marked line with every figure, not speed.

**What should change next**

1. Show the quotes that were found, also when they answer only a part. This touches 6 questions and is a small change.
2. Rank tables better, and search with the words the reports use. This touches the most questions and takes longer.
3. Read "both years" as both years (question 3 got only 2025), and show the inputs of a ratio.

### What this does not show

- **Three runs are no measure of chance.** Both systems use temperature 0 and a fixed seed, so they gave the same scores each time, and only one answer changed its words. How much another seed would change was not measured. Later it turned out that the three runs were alike also because they asked everything in the same order: the answers depend on what the server handled before. On 22 December, 24 of 60 answers of the app had other words than the day before, in 8 of the 20 questions ([load test](load-test.md#quality-after-the-change)). The app moved by one point and up to three figures, plain RAG by three points and one figure.
- **Twenty questions show kinds of errors, not a rate.** One question more or less is 5 percentage points.
- **Question 14 is no fair test.** After an earlier trial of the planner, the app was given a name for exactly the line this question asks for. Without it, the app has 15 of 45 figures and plain RAG 11. Its answer has every point because it names the difference in tax, but its first sentences compare the lines as printed: they put MVM above MOL in 2024, and on a common basis MOL was higher.
- **One person scored the explanations, and knows the project.** The sheet hid the systems, but the app's style can give it away. The totals for figures, false statements and the cross-check were known to the person before the points were handed in.
- **The scoring by code is generous.** It accepts an amount without the word million, as in all three amounts of plain RAG in question 14, and does not see a figure that is right but stands for something else. A page only has to stand somewhere in the answer. In the stored answers, no point rests on that.
- **The scoring was corrected after the answers were read.** Three expected figures of question 15 got the minus that the PDF prints, and a plus before such a figure now counts as wrong. This took one figure from plain RAG (15 to 14) and none from the app. The rule that it is right to say no stood in the question file from the start, but the code did not apply it. Without it, 1 answer of the app and none of plain RAG would be fully right.
- **Plain RAG has handicaps of its own.** It gets eight passages in all. The app judges eight for each company, and eight more if none fits: 16 on question 20, 24 on question 8. On question 12, about MVM, five of the eight passages came from MOL. The passages know their report only in the search by words, not by meaning. Six passages with nothing but a page header were left in by mistake and can take a place. What this costs was not measured. This was corrected before the second evaluation.
- **No real analyst asked these questions.** The expected answers were also written and cross-checked with language models. Code checks that every figure and quote is on its page, but no person has checked them all.

### The questions

Figures, pages and points in one run. The reasons are in [failures.yaml](../evaluation/results/first/failures.yaml).

| No. | Question | Figures, app | Figures, plain RAG | Points, app | Points, plain RAG |
|--:|---|--:|--:|--:|--:|
| 1 | MOL net debt end 2025? | 0 of 1 | 0 of 1 | 0 | 0 |
| 4 | When does MVM's debt fall due? Maturity table as at end 2025 | 0 of 5 | 0 of 5 | 1 | 0 |
| 6 | MOL 2025 capex, sustaining vs growth | 1 of 1 | 0 of 1 | 1 | 2 |
| 12 | Cash and undrawn committed facilities at MVM, Dec 2025 | 0 of 4 | 0 of 4 | 0 | 0 |
| 17 | Extra taxes MOL paid in 2025 because of government measures (windfall tax, Urals-Brent levy, whatever they call it), and where they are in the P&L | 1 of 3 | 1 of 3 | 0 | 0 |
| 3 | Net debt / EBITDA for MOL and MVM, both years, same definition for both please | 2 of 4 | 0 of 4 | 2 | 0 |
| 9 | Interest cover MOL 2025, EBITDA based | 1 of 3 | 0 of 3 | 0 | 0 |
| 14 | Operating cash flow before working capital, MOL vs MVM, 2024 and 2025 | 4 of 4 | 3 of 4 | 2 | 0 |
| 18 | How much of MVM's revenue is regulated and how much is market based? 2025 | 0 of 2 | 0 of 2 | 0 | 1 |
| 20 | Compare the share of floating-rate debt at MOL and MVM at end 2025, after swaps | 0 of 2 | 0 of 2 | 1 | 1 |
| 8 | Did either auditor qualify the opinion on MOL or MVM for 2024 or 2025? Any emphasis of matter? | none needed | none needed | 1 | 1 |
| 10 | Why did MOL's downstream result come out the way it did in 2025? I care about margins vs volumes vs outages | 1 of 4 | 0 of 4 | 1 | 1 |
| 15 | what's going on with MVM working capital in 2025 | 3 of 3 | 2 of 3 | 0 | 0 |
| 24 | Does the Hungarian state guarantee any of MVM's borrowings? | none needed | none needed | 1 | 0 |
| 2 | What drove MVM's EBITDA in 2025 versus 2024? Split by segment if you can, and tell me what management says versus what the numbers show. | 2 of 5 | 3 of 5 | 0 | 1 |
| 7 | How does the state compensate MVM for selling energy to households at regulated prices, and how much was booked in 2024 and 2025? | 0 of 2 | 0 of 2 | 0 | 1 |
| 13 | Is MOL's reported EBITDA for 2025 the same thing as its clean CCS EBITDA? Show me the bridge | 1 of 3 | 2 of 3 | 0 | 1 |
| 5 | Where are MOL's bonds trading now vs the Hungarian sovereign? | none needed | none needed | 1 | 1 |
| 11 | What does MVM pay for its long-term Russian gas and what is the price formula? | none needed | none needed | 1 | 1 |
| 16 | How close is MVM to its financial covenants, and what are the exact levels? | 3 of 3 | 3 of 3 | 1 | 0 |
