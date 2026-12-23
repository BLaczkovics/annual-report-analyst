# Tasks: Annual Report Analyst

Status: kept up to date until the release on 23 December 2026. Breaks `design.md` into steps that can each be judged finished or not.
Requirement IDs are in `requirements.md`. G-numbers are the project goals, listed there in section 3. AC-numbers are the acceptance cases in `design.md`, section 18.

## How to judge whether a task is done

A task is **done** when all five are true. Four out of five is *not done*.

1. Everything under *Done when* is met.
2. The tests under *Tests* exist, carry their requirement ID and pass in CI, not only on one machine.
3. The proof is in the repository and was produced by a command.
4. The user guide covers it, if a person can see or operate it.
5. The decisions in `requirements.md` and `design.md` are up to date, and the commit names the task.

**M0 comes before CI and the user guide exist.** For T01 to T03, condition 2 is replaced by commands whose output is stored as proof. The checksum test of T02 becomes a permanent test in T04.

A task is **blocked**, not done, when something it needs is missing. Then the next task that does not depend on it is taken.

A finished task carries the line `- **Status:** done`. From then on, `make proof` fails if a requirement that is fully covered by finished tasks has no proof.

**Before a task:** read the project goals it serves and its own goal. If the work planned does not serve them, stop and change the plan.
**After a task:** run the whole fast test set, not only the new tests. Then ask what would make this part better, and add it to `docs/improvements.md`.
**After a milestone:** the check in the last section.

## Order

```mermaid
flowchart LR
  T01 --> T03
  T02 --> T03
  T03 --> T04 --> T05 --> T08
  T04 --> T06 --> T08
  T04 --> T07 --> T08
  T06 --> T09
  T07 --> T09
  T07 --> T14
  T09 --> T20
  T04 --> T10 --> T11 --> T12 --> T13 --> T15
  T11 --> T14 --> T15
  T15 --> T16
  T15 --> T17 --> T18
  T08 --> T18
  T09 --> T18
  T15 --> T19
  T14 --> T20
  T18 --> T21
  T19 --> T21
  T20 --> T21 --> T22
  T22 --> T23 --> T24
  T22 --> T25 --> T26
  T22 --> T27
  T26 --> T28 --> T29
  T27 --> T31
  T24 --> T30
  T29 --> T30
  T16 --> T30 --> T31 --> T32
```

---

## M0 Design · Thu 17

### T01 Check the machine
- **Goal:** know that the planned setup can run here before building on it.
- **Needs:** Docker Desktop and WSL updated.
- **Tests:** none; commands only.
- **Done when:** the GPU is visible inside a container; WSL version, free disk, idle GPU memory and any Ollama on the host are known. Every deviation from the design is listed.
- **Proof:** `docs/evidence/T01/machine.txt`, written by `machine.sh` beside it
- **Covers:** MD-3 (first look) · **Goals:** G10, G13
- **Status:** done

### T02 Check the reports
- **Goal:** know that the data exists and has the shape the parser expects.
- **Needs:** internet access; list of sources in `requirements.md`.
- **Tests:** length and checksum of every file against the manifest, run as a command.
- **Done when:** four PDFs and four ESEF packages are downloaded and opened; page ranges are in the manifest; each primary statement has been looked at and compared with the parsing rules. If MVM fails, Magyar Telekom has replaced it.
- **Proof:** `ingest/manifest.yaml`; `docs/evidence/T02/statements.md`, one row per statement: layout, scale, year columns, note column, surprises.
- **Covers:** CO-1, CO-2, CO-4 · **Goals:** G09
- **Status:** done

### T03 Confirm the design
- **Goal:** no known error is left in the design when coding starts.
- **Needs:** T01, T02.
- **Tests:** none.
- **Done when:** every item in section 17 of the design is answered; corrections are made; **the design is approved**.
- **Proof:** commit and tag `m0-design`.
- **Covers:** WW-6 · **Goals:** G01
- **Status:** done

---

## M1 Skeleton · Fri 18

### T04 Project base
- **Goal:** every later step is checked automatically from the first line.
- **Needs:** T03.
- **Tests:** import rule: `analyst` never imports `ingest` or `evaluation`; manifest test: complete entries, and matching checksums where the files are present.
- **Done when:** lint, type check and tests run locally and in CI with one command; versions are locked.
- **Proof:** green CI run.
- **Covers:** WW-4, WW-5, PK-5 (code) · **Goals:** G18, G19
- **Status:** done

### T05 Proof tools
- **Goal:** proof is a by-product of the work, not an extra job at the end.
- **Needs:** T04.
- **Tests:** a requirement without test, proof or manual check makes the check fail; the page shows the right commit.
- **Done when:** `docs/verification.md` is generated and lists every requirement, most of them still open.
- **Proof:** the page itself.
- **Covers:** PR-1, PR-2, PR-3 · **Goals:** G19
- **Status:** done

### T06 Access to the LLM
- **Goal:** one place that talks to the model, and tests that run without it.
- **Needs:** T04.
- **Tests:** replay returns the recorded answer; a changed prompt fails loudly; invalid JSON is retried once, then reported.
- **Done when:** live, record and replay work with the same call.
- **Proof:** test report.
- **Covers:** WW-2 · **Goals:** G10, G11
- **Status:** done

### T07 Containers
- **Goal:** the same start command works on any machine.
- **Needs:** T04; T01 for the GPU part.
- **Tests:** Compose files are valid; services become healthy; the app image has no Docling, Arelle or PyTorch.
- **Done when:** it starts with CPU, with GPU, and with an Ollama reached through a host port. No Ollama is installed on this machine, so a separate container stands in for it.
- **Proof:** three terminal logs, image sizes; AC-13.
- **Covers:** PK-1, PK-2, PK-3 (app and ingestion), PK-4, PK-5 (images) · **Goals:** G13, G14
- **Status:** done

### T08 Thin version, end to end
- **Goal:** something complete can be shown from Friday on.
- **Needs:** T05, T06, T07; one balance sheet entered by hand and checked twice.
- **Tests:** one question through the whole graph in replay mode.
- **Done when:** "What were MOL's total assets in 2025?" gives the right value, unit and page in the browser, started through Compose.
- **Proof:** first version of AC-01; tag `m1-skeleton`.
- **Covers:** GR-3 (first version) · **Goals:** G04, G07, G12
- **Status:** done

### T09 Choose the model
- **Goal:** pick the main model on evidence from this project.
- **Needs:** T06, T07; about 15 test prompts for planning and for writing with references; the three models downloaded the night before (16.6 GB).
- **Tests:** the test script runs on recorded answers.
- **Done when:** the three candidates are compared on valid plans, references followed and tokens per second; the chosen one runs fully on the GPU together with bge-m3; settings are pinned.
- **Proof:** [results table](docs/evidence/T09/models.txt), [`ollama ps` output](docs/evidence/T09/ollama-ps.txt).
- **Covers:** MD-1, MD-3, PK-5 (models) · **Goals:** G10, G11
- **Status:** done

---

## M2 Ingestion · Fri 18 to Sat 19, hard stop Saturday evening

### T10 Read numbers and headers
- **Goal:** no figure is misread because of its format.
- **Needs:** T02 for the real formats, T04.
- **Tests:** one case per format in `docs/evidence/T02/statements.md`: parentheses, hyphen as minus and as nil, decimals, stray comma after a number, three date formats, note lists, wrapped labels with the value in the middle, a HUF row in a table in millions, scale text inside the first data row, missing scale.
- **Done when:** every case passes, and unknown formats are reported instead of guessed.
- **Proof:** test report.
- **Covers:** ING-3 · **Goals:** G09
- **Status:** done

### T11 Parse statements into facts
- **Goal:** each figure becomes a record that knows where it came from.
- **Needs:** T10, manifest.
- **Tests:** saved tables, one per layout; period, scale, page and box are right; a statement over two pages; a label that occurs twice; a label that stands at another height than its figures is reported.
- **Done when:** all statements of one report are parsed and 20 figures chosen at random match the PDF by eye.
- **Proof:** [the list of 20 with page and result](docs/evidence/T11/check-by-eye.md).
- **Covers:** CO-3, ING-1, ING-2 · **Goals:** G09
- **Status:** done. 19 of the 20 were right when checked by eye. The label of figure 8 was repaired in T13.

### T12 Accounting checks
- **Goal:** misread figures are caught before anyone asks about them.
- **Needs:** T11; company files written by hand.
- **Tests:** each rule with a passing and a failing example, with subtracted parts and both cash rules; a last digit off by one fails; each status; MVM's FY2024 total assets become `restated`; a figure with its last digits cut off is named as the likely cause of the failed sum.
- **Done when:** every fact has a status, and the rules behind it can be listed.
- **Proof:** table of checks per statement.
- **Covers:** ING-4, ING-5, ING-6, ING-12 · **Goals:** G09
- **Status:** done

### T13 Second parser
- **Goal:** a failed table gets one more honest chance.
- **Needs:** T12.
- **Tests:** a saved bad parse triggers the fallback, taken from Docling's real output for MVM 2024, page 9, MOL 2024, page 52, and MOL 2025, page 201; the better version wins; a tie keeps the first; two swapped labels are noticed although the sums fit.
- **Done when:** it runs on every failing table, and what still fails is marked `failed`.
- **Proof:** AC-08.
- **Covers:** ING-7, ING-13 · **Goals:** G09
- **Status:** done

### T14 Commentary search data
- **Goal:** text can be found by meaning and traced to a page.
- **Needs:** T11 for the parsing set-up; T07 for bge-m3.
- **Tests:** no passage crosses a page; every passage has company, year, page and kind (commentary or notes); a table row stays on one line; a table that is cut repeats its years; a search by words finds what the search by meaning puts last.
- **Done when:** ten test queries, five for commentary and five for notes, each return a fitting passage among the first 20. They are taken from the 20 analyst questions that are not used in the evaluation.
- **Limit:** if the notes queries do not work by Saturday evening, the notes go back to `docs/improvements.md`, and the commentary is searched alone.
- **Proof:** the ten queries with their results.
- **Covers:** ING-8, RAG-6 · **Goals:** G09
- **Status:** done

### T15 One ingestion command
- **Goal:** the data can be rebuilt by anyone and extended without code.
- **Needs:** T13, T14.
- **Tests:** two runs give the same content; an unchanged file is skipped; an added report gives the same as reading all at once, with the statuses of the year before; a broken report does not cost the others; an interrupted download continues.
- **Done when:** three reports are ingested, then the fourth is added through configuration only. The data file is committed and under 100 MB.
- **Proof:** AC-09; ingestion report with seconds per stage.
- **Covers:** ING-9, ING-10, ING-11, LT-6 · **Goals:** G09, G18
- **Status:** done

### T16 Measure extraction against XBRL
- **Goal:** a number for how good the extraction is, from an independent source.
- **Needs:** T15, ESEF packages.
- **Tests:** pairing never uses the value; repeated labels pair by occurrence; a figure printed negative and tagged positive is not a sign error; a planted wrong value is reported as wrong, not as missing.
- **Done when:** the table exists per statement and company, before and after the fallback, and each mismatch has a cause.
- **Proof:** results file; tag `m2-ingestion`.
- **Covers:** EV-1, EV-2, EV-3, PK-3 (evaluation as a build target of its own) · **Goals:** G15
- **Status:** done

---

## M3 Agent · Sun 20

### T17 Write the 20 questions first
- **Goal:** the test is fixed before the system is tuned, so it cannot be bent to fit.
- **Needs:** T15; the PDFs.
- **Tests:** the file matches its schema; each expected figure is in the database, or printed on its page in the PDF, or follows from others by its formula; questions without an answer name the page that was looked at.
- **Done when:** 20 questions with expected steps, figures, pages and rubric are committed, **before** any prompt is tuned.
- **Proof:** commit date earlier than the first commit of T18.
- **Covers:** EV-4, EV-5 · **Goals:** G02, G15
- **Status:** done

### T18 Plan and route
- **Goal:** the system decides for itself which steps a question needs.
- **Needs:** T08, T09, T17.
- **Tests:** routing for every step type, order of dependent steps, refusal, one retry for an invalid plan; a question without a year takes the latest one; "current and non-current liabilities" gives two lines, not their total; figures that a planned ratio looks up anyway are not planned twice; input that is no question, such as "test", "MOL" or "What can you do?", gets a short note on what can be asked, not an invented plan; "cash MOL" gives the latest year, not the first one (found on 17 December). The figure of another year or company is never given in place of the one asked for (found in the review on 18 December).
- **Done when:** plans are compared with the expected steps of the 20 questions, and the hit rate is known.
- **Proof:** plan table; AC-04.
- **Covers:** GR-2, GR-7 · **Goals:** G04, G05, G06, G07
- **Status:** done

### T19 Figures and ratios
- **Goal:** exact answers without the LLM.
- **Needs:** T15.
- **Tests:** each ratio against a hand calculation; EBITDA equals the figure both companies report themselves, in both years; missing, `failed` and `unchecked` inputs are refused by name; a `restated` input gives both results, the later report first; the parts of a change add up exactly to the change, also where costs are printed as positive numbers; "MVM net debt 2025" is debt minus cash, calculated by the tool. On 17 December the model subtracted equity instead, in words and with right figures. Never a failed figure, also not as a part of a change. A figure asked for is in the answer or named as missing. The line is named as printed. Years that a company changed in between are not compared without a warning (the last four found in the reviews on 19 December). A ratio has a change too, with its direction.
- **Done when:** lookup, ratio and change tools work alone and inside the graph.
- **Proof:** table of hand calculations against the tool.
- **Covers:** TL-1, TL-2, TL-4, TL-5, GR-6 · **Goals:** G08
- **Status:** done

### T20 RAG subgraph
- **Goal:** a search module that judges its own results.
- **Needs:** T09, T14.
- **Tests:** filters; second pass with a changed query; "no evidence"; runs without the main graph. Several searches for one question in the same reports do not multiply the time: 10 of 46 plans have more than one (found on 18 December). A question that also asks for a figure is searched by its topic.
- **Done when:** it works alone and as a step of the graph, and the two rerankers have been compared. A small model for rewriting and grading is tried on the same labelled passages.
- **Proof:** AC-07; comparison table.
- **Covers:** GR-1, GR-3, RAG-1, RAG-2, RAG-3, RAG-4, RAG-5, TL-3, MD-2, MD-4 · **Goals:** G03, G08
- **Status:** done

### T21 Write the answer
- **Goal:** readable answers in which no number comes from the model.
- **Needs:** T18, T19, T20.
- **Tests:** references become value, unit and page; a missing result is named; "is debt higher than equity?" gets a clear yes or no. For this the model needs to know the order of the values, which it does not see in the thin version. The sentence does not call a figure by a name it does not have: for "MOL ffo / net debt 2025" it said that the ratio was HUF 674,824 million, and for an interest cover on EBIT it gave the one on EBITDA. The printed name beside the figure shows it since T19, but the sentence is still wrong (found on 18 and 19 December). A question with a wrong premise is corrected: to "why did mol's operating cash flow fall" it answered that it fell, although it rose. One note stands for several lines, and five remarks for one comparison are too many. A result the tools do not have, such as an average, is named as missing. What the search did not find is never claimed: to "Does MOL own aircraft? And what was its cash in 2025?" it wrote "MOL owns aircraft" above "I found nothing about this". A passage that only comes close is not called an answer, because the search keeps such passages for 7 of 10 questions without an answer. If the model cannot be used for the sentence, the figures are still given (found on 20 December).
- **Done when:** all five question types give an answer, and the share of drafts that break the format is known.
- **Proof:** traces, one per type; AC-02, AC-05.
- **Covers:** UI-1 (content) · **Goals:** G07, G12
- **Status:** done

### T22 Verify and loop back
- **Goal:** nothing unsupported reaches the user.
- **Needs:** T21.
- **Tests:** each verifier check with a passing and a failing case, including `unchecked` and `restated` facts with and without their label, and a `failed` fact; one loop, never two; the sentence is removed and the user is told. Since T21 code writes the sentences about figures, so these checks are about sentences from passages: a sentence that calculates in words is rejected even if every number is right; a cause that the quote does not name, such as "due to improved operational performance", is rejected as well (found on 19 December). Also found on 21 December, all with a true quote: a number of a table row given for the wrong year, with the wrong sign (a loss in brackets as a profit), with the wrong unit or scale, or under the heading of another table on the page; the direction of a row, such as "rose by 3%" for (3); "fell to" for "fell by"; two numbers of one sentence swapped; the figure of a segment given as that of the group
- **Done when:** planted errors of every kind are caught; it is known how many wrong sentences pass and how many right ones are stopped on sentences the checks have not seen; a stopped sentence is replaced by its quote or named as missing. (Changed on 21 December: code that compares words cannot let every right sentence through. The numbers are in `design.md`, section 6.)
- **Proof:** AC-03, AC-06; tag `m3-agent`.
- **Covers:** GR-4, GR-5, WW-3 · **Goals:** G05
- **Status:** done

---

## M4 Interface and evaluation · Mon 21

### T23 Finish the interface
- **Goal:** a viewer understands what the agent did without reading code.
- **Needs:** T22.
- **Tests:** Streamlit tests: steps appear, sources open, refusal and recorded mode are shown; the downloaded spreadsheet holds the figures of the answer, and its formulas give the same ratio; each source links to the right file and page; the example questions on the empty page all get an answer; a figure that two statements print differently is shown as such, not as a wrong sum; an answer with many figures, such as two companies in three years, is a table and not a list of ten sentences (found on 20 December); the steps stay with every answer after the next question, and nothing of an old answer is shown twice while a new one is written (found on 17 December).
- **Done when:** plan, steps, times, passages with scores, and sources are visible for each question type.
- **Proof:** screenshots for AC-01 and AC-02.
- **Covers:** UI-1, UI-2, UI-3, UI-4, UI-5, UI-6, UI-7, UI-8, UI-9 · **Goals:** G12
- **Status:** done

### T24 User guide
- **Goal:** a stranger can operate every feature.
- **Needs:** T23.
- **Tests:** links and commands in the guide are checked by a script.
- **Done when:** each section has its four parts, and every command in it was run as written.
- **Proof:** the guide; one recording of AC-03.
- **Covers:** DOC-2 · **Goals:** G17
- **Status:** done

### T25 Evaluate agent and baseline
- **Goal:** know how good it is, and whether the agent is worth its time.
- **Needs:** T22, T17.
- **Tests:** scoring of figure and page on known right and wrong answers. A run in which a model had to be loaded again does not count: an open page of the app loaded its own model every five seconds and made small models look two to ten times slower (found on 20 December). The same search can be judged differently in two runs, so results are given as a range over the three.
- **Done when:** both systems are scored on the 20 questions in three runs, every failure has a cause, the checking time is measured (EV-10), and conclusions are written.
- **Proof:** AC-11.
- **Covers:** EV-6, EV-7, EV-8, EV-9, EV-10 · **Goals:** G02, G15
- **Status:** done

### T26 Fix what the evaluation found
- **Goal:** use the result, not only report it.
- **Needs:** T25. **Limit:** half a day.
- **Tests:** a failing test for each cause before its fix. Known from the one run of the planner on 18 December, left as they were so that the 20 questions are not used for tuning: in question 3, "both years" is not seen as a period, so code takes only the latest year although the model planned both; in questions 1 and 14 a similar line is looked up and the text is not searched. Question 14 now has a line of its own (T19), so it is no fair test any more. "2023 and 2025" is read as a range, so 2024 comes with it (found on 19 December). Staff costs and the profit of minority owners are in the database but have no name the planner can ask for, so it searches the text or takes a similar line; "closing balances" and "drop" bring one year instead of two (found on 21 December with 30 new questions).
- **Known from T25:** the most frequent causes and all failures are in `evaluation/results/failures.yaml`. The baseline has a fault to correct before the next run: the pages of the statements are cut one statement at a time, so six passages hold nothing but a page header. New answers need new points by hand.
- **Done (21 December):** known lines are looked up before the text is searched, the search also uses the words of a report, useful quotes are shown, the baseline has no header-only passages. Added with approval: calculations with any lines (TL-6), because a user asked for "total current and non-current other assets" and got no answer.
- **Done when:** the most frequent cause is fixed, and the evaluation is run again. The first result stays in the history.
- **Not met (21 December):** the evaluation was run again and the first result is kept, but the most frequent cause is not fixed. A passage that was not found still touches 8 questions of the app instead of 10. Tables are still missed. The answers got slower (21 s instead of 12.6) and have 5 false statements instead of 3. See `docs/evaluation.md`.
- **Closed (21 December) with this condition not met**, by decision: fixing the search for tables takes longer than the half day of T26, and the time of the answers belongs to LT-5.
- **Proof:** before and after table; tag `m4-evaluation`. TL-6 and WW-1 are shown on their own in T32, because this task is not done.
- **Covers:** none · **Goals:** G15

### T27 Replay mode
- **Goal:** someone without a GPU or time for downloads can still see it work.
- **Needs:** T22.
- **Tests:** starts without Ollama; the notice is shown; an unrecorded question is refused clearly.
- **Done when:** one command starts it, and the recorded questions work.
- **Done (21 December):** `docker compose up replay` starts it; the 5 examples and the 20 evaluation questions are answered from recordings, each one tested. A fresh clone, built with an empty builder, gave its first answer after 97 s.
- **Proof:** replay part of AC-10 (`docs/evidence/AC-10-replay/`).
- **Covers:** PK-7 · **Goals:** G11, G18
- **Status:** done

---

## M5 Performance · Tue 22, morning

### T28 Load test
- **Goal:** measured latency under load, with the time split by step.
- **Needs:** T26; evaluation settings unchanged.
- **Tests:** the runner on a fake model with known delays gives the right percentiles and waiting times.
- **Done when:** 200 different queries ran, at one and at higher concurrency, without unexplained errors.
- **Done (22 December):** 200 different queries one at a time, the first 50 of them again at two and at four at once, 300 answers without an error. Not 200 at every level: the same work is done at each, only the waiting changes.
- **Proof:** raw results and table (AC-12, first half), `docs/load-test.md`.
- **Covers:** LT-1, LT-2, LT-3, LT-4 · **Goals:** G16
- **Status:** done

### T29 Bottleneck and optimisation
- **Goal:** explain the latency and show that the explanation is right.
- **Needs:** T28.
- **Tests:** the evaluation again after the change, to see whether quality moved.
- **Done when:** the bottleneck is named from the numbers; one or two proposals are written; at least one is measured before and after on the same queries.
- **Done (22 December):** the bottleneck is the language model, which writes for 70% of the time and had one slot. Two slots on a graphics card: median 10.4 → 3.5 s with two at once, 22.3 → 13.1 s with four, the same alone. Asked again, the 20 questions show no change in quality. All points are by hand, 17 of them for new texts. Not solved: one person alone waits as long as before. The second proposal, for that, is number 21 in `docs/improvements.md`.
- **Proof:** AC-12 complete; tag `m5-performance`.
- **Covers:** LT-5 · **Goals:** G16
- **Status:** done

---

## M6 Release · Tue 22 afternoon, Wed 23 buffer

### T30 README
- **Goal:** the project explains itself in a few minutes.
- **Needs:** T16, T24, T29.
- **Tests:** links, commands and quoted numbers are checked against the results files.
- **Done when:** problem and reasons, architecture, decisions, model trade-offs, results with conclusions, limits and start-up are covered, with the Hungarian summary first.
- **Proof:** the README, read once against the project goals line by line: `docs/evidence/T30/goals.md`.
- **Covers:** DOC-1, MD-5, PK-4 (sizes) · **Goals:** G01, G02, G11, G17
- **Status:** done

### T31 Fresh clone
- **Goal:** it works for someone who has only the link.
- **Needs:** T27, T30.
- **Tests:** CPU, GPU and replay, each from an empty folder, following only the README.
- **Added in T30:** while the models are still downloading, the page already offers the examples, and a click ends in an error. In replay mode, the list of questions is gone after the first answer. Both are fixed.
- **Done when:** all three reach a first answer. Anything that had to be known in addition is now in the README.
- **Proof:** AC-10: `docs/evidence/AC-10-replay/`, `AC-10-cpu/` and `AC-10-gpu/`. The page during the download: `docs/evidence/T31/`.
- **Covers:** PK-6 · **Goals:** G18
- **Status:** done

### T32 Final run and release
- **Goal:** what is claimed matches what is released.
- **Needs:** all others.
- **Tests:** everything.
- **Done when:** all proof is produced again on the final code, and what cannot be repeated is listed with its reason; `verification.md` has no open row; the last check against the goals is clean.
- **Proof:** tag `v1.0`.
- **Covers:** PR-4, WW-6, WW-1, TL-6 · **Goals:** G15, G17, G18, G19
- **Status:** done

## After `v1.0`

### T33 The spreadsheet on the page
- **Goal:** see what the file holds before downloading it. It was number 11 of the improvements.
- **Needs:** T23, T32.
- **Tests:** the page shows the same sheets and values as the file, checked by reading the file back.
- **Done when:** the figures, results and quotes of the file can be opened below the download button, and the proofs made on the page are made again.
- **Proof:** `docs/evidence/AC-01/`, `AC-02-page/`, `AC-03-page/`, `T23/` and `AC-10-replay/`. Tag `v1.1`.
- **Covers:** UI-6, PR-4 · **Goals:** G12
- **Status:** done

### T34 No figure of another period
- **Goal:** a question about nine months, a day in June or 31.12.2022 never gets the figure of another period unsaid. Found after the release: six of six such questions got one.
- **Needs:** T19, T32.
- **Tests:** dates in every usual spelling, parts of a year, the beginning of a year, and whole years that must still be answered. No other question collected so far is read in another way.
- **Also:** the average of an amount is worked out, another currency is named as missing, and a change that does not fit the rounded values is explained.
- **Done when:** the real model answers or refuses the questions of the proof as expected, and the answers to the 20 questions keep every word.
- **Proof:** `docs/evidence/T34/`, `docs/evidence/T32-answers/`. Tag `v1.1`, as for T35 to T37.
- **Covers:** GR-2, GR-6, TL-6 · **Goals:** G05, G08
- **Status:** done

### T35 Both companies in one spreadsheet
- **Goal:** all figures and ratios side by side, without asking for each. It needs no model.
- **Needs:** T33.
- **Tests:** every figure equals the one the app gives, every ratio is worked out again from the cells, and every figure has a page and a status.
- **Done when:** the file can be downloaded from the page, in replay mode too, and a new company appears in it without new code.
- **Proof:** `docs/evidence/T35/`.
- **Covers:** UI-6, ING-11 · **Goals:** G12
- **Status:** done

### T36 A quick look that shows more
- **Goal:** someone without a graphics card sees the app decide something: search again, correct a sentence, refuse.
- **Needs:** T27.
- **Tests:** every offered question has its recorded answer, and a missing question mark does not matter.
- **Done when:** the page offers them apart from the 20 questions of the evaluation, which stay complete.
- **Proof:** `docs/evidence/AC-10-replay/`.
- **Covers:** UI-8, PK-7 · **Goals:** G12, G18
- **Status:** done

### T37 A page that is easier to follow
- **Goal:** the page opens at its top and shows an answer from its beginning. It did not: Streamlit keeps a page with an input at its bottom.
- **Needs:** T23.
- **Tests:** in a browser, the title and each question are in sight. Pictures are drawn once. A model that fails while writing is named. The path through the agent comes from the graph itself.
- **Done when:** all of this holds in replay mode and with a model.
- **Proof:** `docs/evidence/T37/`.
- **Covers:** UI-1, UI-2, UI-4 · **Goals:** G12
- **Status:** done

---

## Check after each milestone

Read the project goals again. Then answer in writing, in notes that are not published:

1. **Coverage:** which goals does this milestone serve, and is each one visible in the result?
2. **Direction:** does it still serve the main purpose, a figure one can trust with its page, and an explanation that fits it?
3. **Excess:** what was built that no goal asks for? Remove it or write down why it stays.
4. **Gaps:** which goal is still open, and which task closes it?
5. **Requirements:** did one turn out wrong? Change it, with a reason, before the next milestone.
6. **Improvements:** what would make it better if time were no limit? Update and sort `docs/improvements.md`.

If a goal is at risk, it comes before any extra.

## If time runs short

The core comes first: T18 to T22, T07, T23 (steps and passages), T25 (agent only), T28, T29 (proposals without measurement), T30, T31.
What goes first is listed in `requirements.md`, section 15.

## Improvements

The plan aims at the complete product, and `v1.0` is that product, not a first version of it. `docs/improvements.md` is a separate list: what would make it better still. An entry does not have to be realistic in the time available.

**What does not belong there.** A mistake, an unmet goal or work that a task asks for is done in that task. What is cut for lack of time stays with its own task too. The list is not a place to put unfinished work.

| When | What happens |
|---|---|
| Any time | An idea is written down at once with its use and a way to measure it. Its time is estimated, and the rule below decides where it goes |
| After each task | One question: *if time were no limit, what would make this part better?* "Nothing" is a valid answer |
| After each milestone | Use the product like the analyst in `requirements.md`, then go through failed questions, new weak points and anything that was annoying to use. Add, merge, delete and sort the entries |
| When an idea turns out to be needed, or small after all | It becomes a requirement with a task |
| After `v1.0` | The list is worked through from the top. The README names the first three as next steps |

**Project or improvement.** The estimate covers everything: code, tests, documents, checking by hand, runs of the evaluation or the load test, and waiting for a person or a download.

- **30 minutes or less:** it becomes part of the project, with a requirement and a test. It is built at once, or in the task that creates what it builds on.
- **More than 30 minutes, or nobody can say:** it goes on the list, with the reason.
- If building takes more than twice the estimate, it is stopped and moved to the list.
- A small idea still has to serve a goal. If a goal of the current milestone is at risk, the goal comes first.

For comparison: T06 and T10 took about 10 minutes each, with tests, documents and CI. What takes long is rarely the code. An idea that changes a prompt is small before the evaluation has run, and large afterwards.

**Building an improvement.** One improvement, one branch, one pull request. It is merged only if it is finished, all checks pass, and the measure named in the list shows that it helped. If it can change an answer or the latency, the evaluation or the load test runs again first.
