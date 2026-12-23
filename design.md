# Design: Annual Report Analyst

Status: approved 17 December 2026, kept up to date until 22 December. Implements `requirements.md`; `tasks.md` breaks it into steps.

## 1. Overview

```mermaid
flowchart LR
  subgraph offline [Ingestion, run once]
    PDF[4 PDFs] --> D[Docling] --> N[Normalise] --> C[Accounting checks]
    C -- statement fails --> P[pdfplumber] --> N
    C --> DB[(DuckDB file)]
    D --> T[Commentary chunks] --> E[bge-m3] --> DB
  end
  subgraph online [One question]
    Q([Question]) --> plan
    plan -- fact, ratio or change step --> facts
    plan -- narrative step --> research[["research (RAG subgraph)"]]
    plan -- out of scope --> END1([Refusal])
    facts -- ratio or change step --> calculate
    facts -- narrative step --> research
    facts --> synthesise
    calculate -- narrative step --> research
    calculate --> synthesise
    research --> synthesise
    synthesise --> verify
    verify -- failed, first time --> synthesise
    verify --> END2([Answer])
  end
  DB --> facts
  DB --> research
```

Two rules hold everywhere:

1. **The LLM never produces a figure of the statements.** It points to a result, and code writes the value. A number from a passage has to stand in the quoted words.
2. **Nothing unchecked is presented as checked.** Every fact carries its status to the screen.

## 2. Open items from the requirements, settled here

| ID | Decision | Reason | Rejected |
|---|---|---|---|
| D26 | The LLM writes no sentence about figures. It chooses from true statements that code made, and code renders value, unit and page. For passages it quotes, and code checks the quote (changed in T21) | A model cannot mistype a figure it never types, or misname one it does not write about | References such as `[f3]` in sentences of the model, the first version: right figures in false sentences. Free text checked afterwards: a correct number on the wrong year would pass |
| D27 | No separate API. UI, evaluation and load test use the same class `Analyst` | The limit is the GPU, not HTTP. A third service adds code and failure points without changing any result | FastAPI service; worth adding once there is a second client |
| D28 | Commentary vectors live in the same DuckDB file and are searched exactly | About 1,800 chunks need no index. DuckDB calls its vector index extension experimental, with known persistence issues [1] | Qdrant or Chroma: one more service for no gain at this size |
| D29 | Reranker: a MiniLM cross-encoder as ONNX on CPU. `bge-reranker-v2-m3` int8 was compared with it and is slightly better, but takes over ten times as long on a CPU (section 7) | The text is English. MiniLM is 23 MB quantised [2], the int8 bge build is 571 MB [3]. Neither needs PyTorch or GPU memory | Reranking through Ollama: no official endpoint found |
| D30 | Start with one LLM for every node | One model cannot cause model swapping. A second is added only if it passes MD-2 | Two models from the start |
| D31 | Main model: `qwen3:8b`, chosen in T09 from `qwen3:8b`, `granite4.2:8b` and `ministral-3:8b` | All Apache 2.0. 17 cases, three runs, same prompts: 39, 27 and 39 of 51 right. The rule written before the test says that the faster model wins when the best two are close (1.2 s and 1.3 s for each call). The result is a narrow one: `docs/evidence/T09/`. LFM2.5 was dropped: its licence stops free commercial use at USD 10 million revenue [4], so it is not open source | `lfm2.5:8b` |

## 3. Repository layout

```
src/analyst/
  config.py        settings from environment, one place
  types.py         Fact, Calculation, Change, Passage, StepResult, Answer (Pydantic)
  plans.py         kinds of step, the schema for the model, the order of the tasks
  question.py      years and companies, as read in the question
  dates.py         dates and parts of a year in the question
  settle.py        from the draft of the model to the plan of the app
  calculations.py  whether lines the model picked fit the question, and the steps for them
  store.py         read-only access to DuckDB: facts, chunks, vector search
  verify.py        checks each sentence about a passage, no LLM
  quotes.py        finds a quote in its passage and completes it
  support.py       whether a quote supports a sentence: rules for every kind of quote
  rows.py          the same for rows of tables
  prose.py         the same for running text
  tables.py        what each number of a table row is: year, change, unit
  amounts.py       numbers in a sentence, with unit and year
  wording.py       words for directions, causes, limits and negations
  tools.py         lookup_fact, compute_ratio, explain_change, work_out, search_reports
  ratios.py        ratio definitions: inputs, formula, unit
  statements.py    what is true about figures: higher, lower, rose, fell
  claims.py        what a question claims about a figure
  cite.py          how a figure is written into an answer: value, source, definition, remarks
  compose.py       puts the answer together
  llm.py           one client, three modes: live, record, replay
  graph/           state.py, prompts.py, nodes.py, routing.py, build.py
  rag/             graph.py, search.py, rerank.py, prompts.py, __main__.py    (runs on its own)
  pictures.py      cuts the cited table out of the picture of its page and marks the figure
  workbook.py      an answer as a spreadsheet, with ratios as formulas
  ui/              Streamlit: app.py, start.py (first page), turn.py (a question and its steps),
                   show.py (answer, sources, passages), describe.py (a step in one line),
                   preview.py (the spreadsheet on the page), comparison.py (all figures in one
                   file), path.py (the way through the agent), scroll.py (what stays in sight)
ingest/
  manifest.yaml    files, checksums, page ranges
  companies/       mol.yaml, mvm.yaml: label mapping and subtotal structure
  manifest.py  download.py  parse.py  normalise.py  check.py  fallback.py  pictures.py  chunk.py  database.py  run.py
evaluation/
  questions.yaml, questions.py      the 20 questions with expected figures, pages and rubrics
  answers.py  baseline.py  score.py  timing.py    both systems, their scores, the timing of a person
  load.py                           load test
  xbrl.py  tagged/  extraction.py  add_report.py  figures against the companies' own tags
  models.py  plans.py  search.py  passages.py  calculations.py  sums.py  sentences.py
                                    one part of the app each, with its own cases beside it
  results/         committed outputs, with date and configuration
tests/             unit/, graph/, ingest/, ui/, recordings/
tools/             evidence.py, verification.py, trace.py, guide.py, fresh.py, image.py, repo.py
docs/
  manual-checks.yaml  checks done by a person, with the date
  user-guide.md    how to operate each feature, with screenshots
  users.md         who it is for, and which tools exist
  evaluation.md, load-test.md  results and what follows from them
  improvements.md  what would make the product better after v1.0
  verification.md  generated: requirement, test, proof, result
  evidence/        one folder per acceptance case or task
data/
  analyst.duckdb   committed
  pages/           pictures of the 18 pages with statements, committed
  raw/             downloaded reports, not committed
```

`analyst` imports neither `ingest` nor `evaluation`. A test enforces this (WW-4).

## 4. Data model

| Table | Columns |
|---|---|
| `reports` | id, company, fiscal_year, title, sha256, url, fingerprint (of the settings it was read with) |
| `facts` | id, report_id, statement, row_no, label, occurrence, item (nullable), year, value DECIMAL, value_printed, currency, scale, marks, page_pdf, page_printed, bbox, parser, remark (nullable), status |
| `checks` | id, report_id, statement, year, rule, fact_ids, expected, actual, passed, missing (lines that were not read), hints, signs (1 or -1 for each figure; empty if the sum only splits the total between owners) |
| `chunks` | id, report_id, kind (commentary or notes), section, text, page_pdf, page_printed, embedding FLOAT[1024] |

- Values are stored in full units as DECIMAL, never float. The printed scale is kept for display.
- A label alone does not identify a row: MVM's balance sheet has two lines called "Derivative financial assets". `occurrence` counts repeats from the top of the statement.
- `marks` keeps what was removed from the printed text: a footnote star or a stray comma.
- `checks` makes every status explainable: for any fact, the rules that covered it can be listed. `passed` is empty for a rule that was impossible. The page must not show such a rule as one that was passed.
- The app opens the file read-only, so concurrent readers are safe.

## 5. Ingestion

**Download.** A file counts as downloaded only when its length and checksum match the manifest. On 17 December the stock exchange server repeatedly closed connections early and still answered 200. So a download continues where the last one stopped, and a file with other content is reported, never replaced.

**Parse.** `DocumentConverter.convert(page_range=…)` once per range in the manifest. Page titles are not used to find statements: MOL's governance pages carry the title "Consolidated Financial Statements", and MVM's file also contains the parent company's statements. Table structure in accurate mode. Page number and bounding box come from each item's provenance. OCR is off; a page without a text layer is an error, not a silent fallback.

**Fonts.** Two of the four PDFs do not contain Arial. Docling looks for tables in a picture of the page that it draws itself, with the fonts of the machine. In an image without fonts it drew empty boxes and found no table on page 8 of MVM's 2024 report. The image therefore has DejaVu fonts. The figures do not depend on this, because they come from the text of the PDF.

**Misplaced labels.** Docling can put one line of a label into the row above. No figure is wrong then, so nothing looks suspicious: in MOL's 2025 cash flow, profit before tax from continuing operations got a label ending in "discontinued operation". The positions show it. A label has to share at least 40% of its height with its figures. On the 18 pages it is 52% or more where the label is right, and 24% or less where it is wrong.

**Normalise.** Pure functions, in this order:

1. Read each page with its own header, then join the rows. MVM's balance sheet and cash flow run over two pages, with the header repeated.
2. Find the header rows and read the period for each value column: `2024`, `31 Dec 2024` or `31.12.2024`.
3. Drop the note-reference column, found by its header "Notes" or "Note III.". Its cells hold `28.`, `15, 18` or `1.,2.,3.`, so it cannot be recognised as short integers. Docling can move the header "Notes" into the first row of figures, so it is looked for there too. Before the column is dropped, each cell must look like a note list. Anything else is reported, because it may be a figure that slipped one column to the left.
4. Read scale and currency from the column header (MOL) or the title cell (MVM). Docling can put this text into the first data row, as in `HUF million 9,178,677`, so it is searched for and removed there too. Missing scale is an error. A row whose label says "(HUF)", such as earnings per share, is in HUF and not in millions.
5. Parse numbers: `1,234`, `(1,234)`, `-1,234`, `496.19`, and `-` or `0` for nil. One stray comma or point after a complete number is removed and recorded in `marks`: MVM printed its 2024 operating profit as `557,359,`. Digits must be grouped by commas and a point has one or two digits after it, which keeps out years, note numbers and `1.234`. Anything else stays unparsed and is reported.
6. Join wrapped labels. Docling does this for MVM but not for MOL. For MOL the figures stand beside the last line, which begins with a small letter. In the fallback, MVM's figures stand between the two lines of the label. Lines without figures are kept as headings. A row with figures for one year only, or without a label, is reported: it is the trace of a shifted cell.
7. Map label to item through the company file, by label and occurrence. Exact match after lower-casing, whitespace clean-up and removal of a footnote star. An item may list several labels, because wording changes between years ("Loss on hedges …" became "Gain on hedges …"). No fuzzy matching: an unmapped label is reported, not guessed.

**Check.** The structure is written by hand in `ingest/companies/`, one file per company:

```yaml
balance_sheet:
  - {total: Current assets, first: Inventories}      # all lines from here to the one above
  - {total: Total assets, parts: [Non-current assets, Current assets]}
comprehensive_income:
  - total: Operating expenses                        # stands above its parts
    first: Material-type expenses
    last: Own performance capitalised
    without: [-of which recognition and reversal of impairment under IFRS 9]
  - total: Operating profit
    parts: [Sales revenue, Other operating income]
    minus: [Operating expenses]                      # costs are printed as positive numbers
cash_flow:
  - {total: Cash flows from investing activities, first: Dividends received (2nd)}
  - total: Profit for the period (profit after tax)
    parts: [{comprehensive_income: Profit after tax}]   # a line of another statement
```

Two more keys serve the tools. `explains: false` marks a sum that only splits a total, such as between the owners of the parent and the others: it checks the figures, but is no reason for a change. `remarks` says what a line has in it that the same line of another company may not, such as leases in the debt of MOL but not of MVM. The answer shows the remark with the figure, because a comparison without it would mislead.

`(2nd)` means the second line with this label. `same_line` lists other wordings of a line, because MVM's "Loss on hedges …" became "Gain on hedges …".

The cash rule differs by company. MVM: opening cash + net change + exchange differences = closing cash. MOL includes exchange differences in the change, and closing minus opening cash equals that change only after its overdraft and held-for-sale lines. Closing cash equals the balance sheet line for MOL but not for MVM, so that rule is used for MOL only.

The tolerance is zero. All 332 sums in the four reports are exact, and any slack would let a misread last digit pass as `validated`. No rule needs an exception, so there is no way to write one.

A rule whose lines were not all read says nothing: it neither passes nor fails, and is reported as impossible. The fallback is tried for it as well.

**Labels in doubt.** A sum proves figures, not labels: a line with the right figure and a wrong label still adds up. So a line whose label stands at another height is `failed` whatever the sums say, together with its two neighbours, because one of them has lost the misplaced words. The same goes for figures without a label. Such a line also counts as missing in every sum, so that it is no evidence against figures that were read correctly.

**Read twice.** Docling works from the picture of a table and can merge or shift rows. So every statement is read a second time with pdfplumber, which knows only the words and their positions:

- Words whose middles are at the same height form a line. Words closer than 5 points form a cell.
- A cell belongs to the column whose header ends at the same place, because figures are aligned on the right. This works without cell borders, which MOL's tables do not have.
- Only the area where Docling found the table is read, with a margin of one line. This keeps out page numbers.
- The cells then go through the same normaliser and the same checks.

**Choose.** If a rule on a statement fails or is impossible, or the parser reported a problem, both versions are compared. The one with more correct sums in the whole report wins. On a tie it is the one with fewer problems and labels in doubt, and if that is equal too, Docling's. Facts still covered by a failing rule become `failed`. If nothing is wrong, Docling's version stays, and every line where the two readings differ is listed for a person (ING-13).

On 17 December this repaired all four misread tables: MVM's balance sheet in both reports, where Docling merged "Liabilities" with "Total equity and liabilities", and one table in each of MOL's reports, where it moved a figure or a label to the wrong row. On the other ten tables the two readings agree completely.

Both parsers read the same text inside the PDF. If that text differed from what is printed, both would be wrong in the same way. The comparison with XBRL covers this.

**Two statements that differ.** A few rules compare a line with the same line in another statement. MOL's report for 2023, read as a test, prints two values for depreciation in 2022: with and without discontinued operations. So a difference between two statements is reported, but is no evidence against a figure that fits the sums of its own statement. There is one condition: both parsers read the figure alike. Two figures in the wrong order also fit all sums of their own statement, and then this comparison is the only one that sees them.

**Restated.** FY2024 values are compared across the two reports. A difference where both figures pass the checks of their own report gives `restated`, for both of them. If one of them failed, it was probably misread, and the other one keeps its status. Both values are kept. Equal values do not make an `unchecked` figure `validated`. This is a main case, not an exception: MVM changed 16 of its FY2024 figures in the 2025 report, among them total assets, current assets and liabilities. MOL changed none.

**Ratios on restated figures (TL-2).** `compute_ratio` accepts `restated` inputs, takes all inputs from the later report, and returns the result on the original figures beside it. Otherwise MVM's current ratio for FY2024 would be refused, although both versions pass every check. `failed` and `unchecked` inputs are refused.

**What moved a result (TL-5).** `explain_change` uses the same hand-written structure as the checks: a result line, the parts that are added and the parts that are subtracted. Each part's change counts with its sign, so the changes add up exactly to the change of the result. It answers "what changed" from the figures; the commentary says why. Both years are taken from the later of the two reports, so a restated year is not compared with an original one.

- The lowest lines of the statement are named, not subtotals. Two stay whole, because their own lines would hide what happened below them: the operating profit inside a net profit, and the cash flow before working capital inside the operating cash flow.
- The five largest effects are named in the answer, the others are added up, and the page lists all of them.
- A period of more than a year is explained year by year, because no report holds three years. The change from end to end is given beside it, unless the company changed a figure in between: then the steps do not join up, and the answer says so. It also says so if the total stayed the same and only lines behind it were changed: four lines behind MVM's operating cash flow for 2024 were, and one effect turned from positive to negative.
- A ratio in money, such as net debt or EBITDA, is split into the effects of its inputs. For any other ratio the change is given in percentage points or as a plain difference.
- A payment is printed as a negative number. Its change is that of the amount paid, or "+38,958" would stand for a fall in capital expenditure. If an expense became an income, or a loss a profit, no percentage is given.

**Any other calculation (TL-6, added in T26).** The 32 lines and 19 ratios the planner knows do not cover a question such as "MOL's current and non-current other assets together". `work_out` adds, subtracts and divides any of the 133 lines of MOL and 150 of MVM, also of both companies or of two years.

- **The model picks lines, nothing else.** In a second call it gets the printed names of all lines, without values, and writes which ones are added, taken away or divided by. The schema lists only lines that exist. The call is made only if the plan needs it.
- **Code decides whether the lines fit.** A wrong sum looks as sure as a right one. So there is no result if the question has no word for two or more of the lines, if something would count twice, such as a total beside its own part, or if lines are only added although the question asks for a share or a difference. If one of several results does not fit, none is given. If one line is not named in the question, the answer says which.
- **A part that is not a line** (a segment, lease liabilities, the number of employees) stops the calculation. The other figures are given, and the text is searched for the part. Numbers from the text have no check, so they are never calculated with.
- **Signs.** A payment counts as the amount paid, however the report prints it. The same goes for net finance costs, which both companies print as a loss, and for income that is printed as what it takes off the costs. If a negative number could mean a gain or a loss, there is no result.
- **One name for each line.** If a label stands in two places, such as MVM's derivative financial assets, its place is added. A line that two statements repeat counts once.
- **Shown:** the formula, and every line with its value and page. The spreadsheet has it as a formula.
- **How good it is.** 20 new questions, asked once: 13 right, 2 with only the parts, 3 searched in the text, 2 wrong. Before T26 it was 2 of 20. One of the wrong results had the remark that the question does not name a line, the other had none. So read the formula (`evaluation/sums.yaml`, `docs/evidence/T26-sums/`).

**Hint for a failed sum (ING-12).** For each figure in the failing rule, the value that would make the rule fit is calculated. If it begins with the printed digits and only has more of them, the figure is named in the report. Nothing is corrected.

**Passages.** Commentary (122 pages) and notes (492 pages) are cut into 1,790 passages of at most 1,400 characters, about 350 tokens.

- The text comes from the PDF's text layer through pdfplumber. It takes about a minute for all four reports. Docling would take most of an hour and adds nothing here.
- Headings are lines in bold or clearly larger type without figures. A passage keeps the last numbered heading and the last one below it, also from the page before.
- Text below 6.5 points is left out: marks of footnotes and labels of charts. So are lines that stand at the top or bottom of at least half of the pages.
- A passage never crosses a page, so it has exactly one page number. When a passage is cut, the last line is repeated in the next one.
- **Tables stay in the text**, one row on one line, also in the commentary: the EBITDA of MVM's segments stands nowhere else. When a table is cut, the line with its years is repeated, because otherwise nobody can tell which figure belongs to which year.

Figures in passages are not facts: no sum checks them, and the answer marks them as quoted (UI-9). The last 21 pages of MVM's notes are left out. They break figures down by single company and activity under the same row names as the group's, and a search would mix them up.

**Store.** `python -m ingest.run` does all of this in one run and writes `data/analyst.duckdb`:

- A new file is built beside the old one and replaces it at the end. The database is never half written. If nothing has changed, the old file stays as it is.
- A report is copied from the old file if its fingerprint is the same. The fingerprint covers its manifest entry with the checksum, its company file and the name of the embedding model, because vectors of two models cannot be compared. It does not cover the program itself: after a change of the code, `--all` reads everything again. A test compares the committed figures with what the code makes of saved pages, so this cannot be forgotten for figures. For passages it can.
- The status of every figure is set again in each run, also for copied reports. A new report can turn figures of the year before into `restated`.
- A report that cannot be read does not stop the others. It keeps the data it had, is named in the report of the run, and the exit code is 1.

**Add a report.** A manifest entry, plus a company file if the company is new. The app takes the companies and years it can be asked about from the database, and the planner is held to them by the schema. The PDF is downloaded, only the new report is read, and the result is the same as reading all reports at once.

## 6. Main graph

**State**

```python
class State(TypedDict):
    question: str
    plan: Plan                                         # steps, what is not covered, refusal
    tasks: list[Task]                                  # in order, with what each one needs
    results: Annotated[dict[str, StepResult], merge]   # by task id
    draft: Writing                                     # what the model chose and quoted
    problems: dict[str, str]                           # rejected sentences, with the reason
    attempts: int
    answer: Answer | None
    timings: Annotated[list[Timing], operator.add]     # seconds of each node, calls of the model
```

**Plan.** One LLM call with a JSON schema. The schema lists the allowed companies, years, lines and ratios, so an unknown one cannot be produced. If the question names companies that have a report, only these are allowed. The app knows five kinds of step:

```
fact(company, item, years)     ratio(company, name, years)
change(company, item, years)   narrative(company, years, topic)
calculation(terms, years)      each term: company, line, year, and + - or /
```

`change` is a kind of its own, because it has to say which line changed. It runs in `calculate`, so it needs no node. The same holds for `calculation`.

The model writes less than that, because an 8B model is unreliable at choices that code can make:

| The model writes | Code settles |
|---|---|
| `asks`: the words of the question each step answers, before the step itself | nothing; quoting first keeps it from planning everything that is related |
| `figure` with the name of a line or a ratio | whether it is looked up or calculated |
| `change` with the name of a line or a ratio | both are calculated by the same tool |
| `calculation`, for a line without a name on its list or for a result of several lines | which lines, in a second call (TL-6), and whether they fit |
| a search for something that is a line, such as "turnover" | the line is looked up instead, if the question asks for the amount and not for a reason or a part |
| the closest name on its list, although `asks` says something else, such as "gross margin" | four such cases become a search, and EBIT is the operating profit |
| the years of a step, and `period`, the words that name them | see below |
| `other_companies`, and `outside` for what no annual report holds | whether these words are in the question; the answer names them as missing |

**The question outranks the model.** Which years and companies a question names is written there, so code reads it (`question.py`, `settle.py`). The schema lists only companies and years that exist, so a model that is asked for 2019 would take another year without saying so. The rules:

- Years in the question win, in any usual spelling: 2024, FY24, 2024/25, 2024-25, "since 2023", "from 2023 to 2025". Figures of other years are dropped, except the year before, to compare with.
- A period such as "since 2023" takes all its years, also if the model stops earlier. "Both years" and "the last two years" are the latest two. "2023 and 2025" are two years, "between 2023 and 2025" three.
- If nothing in the question names a period, the latest report of that company is taken.
- A change in one year is the change since the year before. "Is it rising?" without a year is the change in the latest one.
- A name with an 's that the model keeps quiet about, such as OMV's, is another company. "The Group's" is not.
- The statements hold full years and their last day (`dates.py`). For a quarter, a month, a day within a year or its beginning no figure is looked up. 31.12.2024 is 2024, and 31.12.2022 is a year without figures. In a question with a word for a reason or an event (why, after, despite, following), a month can be the time of the event. If it does not stand directly behind the amount, the figures of the year are given, with a line that they are not for that month.
- If the question names no company, figures must be planned for all of them. Otherwise it probably means another company, and the app asks for the name.
- What the question names and the reports do not have is listed beside the answer.

Then code joins steps that differ only in the years, adds the inputs of each calculation from `ratios.py` as tasks of their own, and puts lookups before calculations before searches. Each task names the tasks it needs. A plan has room for 14 steps, such as seven figures for two companies. If it is full, the answer says that something may be missing.

**Refusal.** `plan` writes it itself, with the reason and two examples of what can be asked, so the graph can end there. The reasons: the input asks for nothing; no annual report holds it, such as advice; the company or the year has no report; no company is named; no valid plan after one retry with the validation error. Whether the reports hold an answer is not decided here: if in doubt, the plan is a search, and the search says that it found nothing.

**Routing.** One function, used by every conditional edge before `synthesise`:

```python
def next_node(state) -> str:
    if "answer" in state: return END       # refused
    task = open_task(state)                # the first one whose own needs have a result
    return NODE_FOR[task.step.kind] if task else "synthesise"
```

No node has both a fixed and a conditional outgoing edge, because LangGraph then runs both paths [5].

**Facts, calculate.** No LLM. Each step stores a result or a named error. Errors do not stop other steps. A tool takes all inputs of a ratio from one report, the latest that has them all. A ratio to something that is zero or negative is refused, because the result would mean nothing.

**Synthesise.** Until T21 the model wrote the sentences about figures, with references such as `[f1]` for values it did not see. The figures were right and the sentences were often false: a debt of 0.76 times equity was "higher than equity", net debt was called "FFO to net debt", and a fall in the question was confirmed although the line rose. Showing the model the values made it better, not safe. So the two parts of an answer are written differently now.

*Figures: the model chooses, code writes.*

- Code compares the values and lists what is true about them, without numbers: which line rose, which company is higher, which side of a ratio is larger (`statements.py`).
- The model gets this list and the names of the figures. It says which statements answer the question, and which figures are something else than what is asked for. It writes no sentence.
- Code writes every figure as a sentence under the name of its own line, with the name as printed, unit, report and page.
- Code reads in the question itself what it claims about a line (`claims.py`): yes or no, a wrong premise such as "why did it fall" when it rose, a limit such as "above 3x". It also finds averages and one side of a ratio ("FFO / net debt"), because the model misses them. Code works out the average of an amount from the figures it shows. It names what it does not do: an average of ratios, a median, another currency. Code recognises such a question only by its whole form. For any other wording it says neither yes nor no and corrects nothing, and the answer has only the true statement. A list of wordings to avoid was tried first, and there was always one more.

*Text: the model judges, quotes, then says it.* One call for each search, with the passages that were kept.

- First it says whether the passages state what is asked: yes, partly or no. The order matters: after writing three sentences it said "yes" nearly always.
- Then it copies up to three sentences or table rows, and says each in one sentence of its own. If they are written again, what is new is added to what was right.
- With "no", the answer says that no passage states it, and gives the closest quotes in the words of the report. Until T26 it named only their pages. In the first evaluation, that threw away useful quotes in 6 of 20 questions.

If the model cannot be used, the answer still has every figure and the pages that were found.

Below the answer stand the formula, the effect of single lines on a change, and one remark for each company on how it draws its lines. If a company changed its figures between the years that are compared, the answer says that they are not fully comparable. MVM did so for 2024. Its 2025 report prints new balances for the beginning of 2024 as well, in a note that is not read, so 2023 stays as first published.

**Verify.** Code. Sentences about figures need no check, because code wrote them from the results. A sentence about a passage is rejected if:

| Check | Fails when |
|---|---|
| Quote | the words are not in the passage, or are put together from lines that do not belong together, or begin inside a word ("current" of "non-current"), or are only the end of a sentence that began on another page. Code completes half a sentence, so that no "not" or "except" is lost |
| Number | it is not in the quote. Rounding is allowed, also from millions to billions, and so is a difference or percentage between two years that code can work out from the row. All other calculations of the model are stopped, also right ones |
| Year | the number or the event belongs to another year, by the column of a table or by the words beside it |
| Sign | a loss in brackets is given as a profit, or a profit as a loss |
| Unit | another currency, scale or physical unit than the quote or the lines above the table |
| Row | the sentence does not name what the row is about, or names what another row is about, the row stands below another heading, or two rows are exchanged |
| Column | code cannot tell which year or part a column is. It does not guess |
| Subject | the figure of a segment, division or subsidiary is given as that of the group, or a country is exchanged |
| Direction | "rose" for "fell", or against the numbers of the row |
| Change | the size of a change is given as an amount, or the other way round |
| Limit | "at least" for "at most", or "up to" left out |
| Not | what the quote negates is said without it, or the other way round |
| Cause | a reason that the quote does not give, or gives for something else |
| Calculation in words | "twice", "plus", "on average", if the quote does not say it |
| Addition | a superlative, a number in words, a month, or a whole clause that the quote does not have; or words such as "indicating" |

**How it reads a table.** The text of a PDF has no columns. A row counts as understood only if the line above names as many columns as the row has numbers, or if the numbers show it themselves: this year, last year, difference, percentage; or parts and their total. About six of ten table rows in the passages are understood. For the others the sentence is not accepted, and the row itself is shown.

First failure: back to `synthesise`, with the sentence and the reason. The sentences that were right stay, and so does every true quote. Second failure: if the quote is in the passage, the quote itself is shown, a table row together with the header above it, and the answer says what the quotation marks mean. If not, the sentence is removed and the user is told. There is never a third draft. Nothing that a draft quoted disappears without a word.

**How good it is.** Measured on sentences that were judged against their passage. Only the first run on a set that the checks had not seen counts:

| Set, first run | Wrong sentences caught | Right sentences stopped |
|---|---|---|
| Held-out, mostly written by the model | 78 of 99 | 33 of 130 |
| Second, written for the test | 74 of 92 | 41 of 84 |
| Third, written for the test | 44 of 60 | 20 of 60 |

So on unseen sentences about one wrong sentence in four or five passes, and between a quarter and a half of the right ones are stopped. After each run the checks were improved. On the same sets they now catch 95, 84 and 52, and stop 22, 29 and 12, but these sets are no longer unseen. The sets are in `evaluation/`, the first runs in `docs/evidence/T22*`.

What a stopped right sentence costs: a second draft, then the report's own words in place of the sentence. In a live run of 50 questions 38 of 93 sentences of the first draft were stopped, 12 questions needed a second draft, 8 answers showed a quote and 4 left something out. The checks are strict on purpose, because a wrong figure costs an analyst more than a quotation. Figures from the statements are not affected.

**Known limit.** The verifier checks words and numbers, not reasoning. A fact added in a few ordinary words can pass, such as "five-year" before "loan", and so can two names that are exchanged. Whether a passage answers the question is the model's judgement. The explanation score in the evaluation covers this.

## 7. RAG subgraph

```mermaid
flowchart LR
  rewrite --> retrieve --> rerank --> grade
  grade -- none relevant, first pass --> rewrite
  grade --> out([passages or no evidence])
```

| Node | What it does |
|---|---|
| `rewrite` | first pass: the question as it was asked, the topic from the plan, and up to three queries of the language model in the words a report would use. Second pass: the model gets the first queries, is told that they failed, and writes up to three others. A query with the same words is not searched again |
| `retrieve` | filter by company and year in SQL, rank by meaning (exact cosine) and by words (BM25), join both by reciprocal rank fusion, top 20 |
| `rerank` | cross-encoder on the 20 pairs of each query and year. The lists take turns until 12 passages are kept, so that no year is left out |
| `grade` | one LLM call for all 12, with one of three verdicts for each |

**Two rankings.** Vectors find a passage that says the same in other words, but blur fixed terms such as "margin call". In the test of T14, meaning alone found a fitting passage for 7 of 10 questions, both rankings together for all 10. The settings are the usual ones from the literature. The words are counted in memory for each search, so no index, extension or service is needed.

**Judging.** One call for all twelve passages. One call for each was more exact, but took longer and lost a third of the fitting ones. With "relevant or not" the model called something relevant for every question, also where the reports have no answer. Three verdicts, and the question repeated after the passages, changed that: "same subject" gives it a place for what only looks right. A cut-off on the reranker's score cannot do this: for a question about cryptocurrencies, which neither report mentions, the best passage has a score of 0.95.

**Several topics.** Topics of one question in the same reports become one search when the tasks are made. Each search costs at least one model call, and 10 of the 46 plans for the building questions have more than one.

The main graph calls it through `search_reports`, which maps a step to the subgraph's input and its output to a `StepResult`. Both states stay separate.

**Questions that also ask for a figure** are searched by their topic alone. With the whole question, the model took a page about the figure as the answer: for "MVM's depreciation and number of employees" it was content with the cash flow page.

**If a model cannot be used** on the way, the search stops with the reason and keeps what it has. The figures of the other steps still reach the answer.

**What was measured** (`docs/evidence/T20/`, `docs/evidence/T20-rerankers/` and `docs/evidence/T26-search/`). 75 labelled searches in `evaluation/passages.yaml`. The prompts were chosen with 27 of them, 20 were written afterwards by someone who had not seen the program. For T26, 28 more were written in the words an analyst uses, not those of a report: 14 to find the fault, 14 to test the fix.

| Searches | A passage that answers is kept: before T26 | now | No answer in the reports, said so: before T26 | now |
|---|---|---|---|---|
| 27 the prompts were chosen with | 19 of 22 | 20 of 22 | 4 of 5 | 2 of 5 |
| 20 written afterwards | 10 of 10 | 10 of 10 | 3 of 10 | 4 of 10 |
| 14 in everyday words | 9 of 14 | 11 of 14 | – | – |
| 14 in everyday words, unseen | 10 of 14 | 12 of 14 | – | – |

- **The search finds well, but says "nothing" too rarely.** It keeps what comes close, such as the general text on cyber risk for a question about actual attacks. So the node that writes the answer must not take a kept passage for an answer.
- **Second pass.** Before T26 it ran in 7 of the 47 searches, all of them without an answer in the reports, and once it found a note that the first pass had missed. Since the first pass searches in the words of a report, no trial shows a gain: in 9 of the 47 and in further searches it only confirmed "nothing". It costs about 5 s then. It stays as a second look before the app says "not in the reports".
- **Queries.** On the first 47 searches, queries written by the model found no more than the question itself, so until T26 the first pass did without them. Those questions were worded too much like the reports. In everyday words, they bring 2 more of 14 searches to a passage that answers. The price is one model call and more passages to judge: about 5 s for a search instead of 3 s.
- **Small models.** `granite4.2:3b` and `qwen3:1.7b` keep about half of the fitting passages of the first set, the main model 83%. They would save only 1 to 2 of about 3 seconds in the model. One model stays (MD-2).
- **Reranker.** Its gain is small: 30 of 32 searches with it, 29 without. The large one finds one more, for about 10 s a search instead of 0.9 s. The load test decided that MiniLM stays: it takes 8% of the time, and leaving it out would change every answer about the text.
- **Not fully repeatable.** The same 27 searches in three rounds: 25 were judged the same each time, in 2 one borderline passage changed, despite temperature 0 and a fixed seed. Between whole runs, "said so" was 3 or 4 of 5. So a difference of one search means nothing.

## 8. LLM access

- One function: `complete(prompt, schema=None) -> str | BaseModel`. Nothing else talks to Ollama.
- Structured output uses Ollama's `format` with a JSON schema [6]. The result is always validated again with Pydantic, because a reported bug made Ollama ignore `format` for one model family with thinking off [7]. The model test covers this case.
- Thinking off, temperature 0, fixed seed, context length pinned. This makes answers nearly, not completely, repeatable: the same request gave "financial metric" or "financial ratio", depending on what the server had handled before. The evaluation therefore runs three times. That is not enough to see it, because the order is the same each time: a day later, 8 of 20 questions got another text (`docs/load-test.md`).
- Modes: `live`; `record` writes each response to `tests/recordings`; `replay` reads it back. The key is a hash of the whole request: model, messages, schema and options. Changing any of them makes the old recording invalid, and the test says so.
- An answer that does not fit the schema is sent back once together with the reason. Repeating the same prompt would not help, because temperature 0 and a fixed seed give the same answer again. An answer cut off at the token limit is reported, not retried.

**LLM calls per question**

| Question | Normal | Worst case |
|---|---|---|
| Figures only | 2 (plan, choose) | 4 |
| Text only, one company | 4 (plan, rewrite, grade, read), 5 if it asks for an amount | 16 (plan 2, lines 2, rewrite 4, grade 4, read 4) |
| A calculation of its own | 2 (plan, lines), 3 if there is a choice of what to say | 6 |
| Both, one company | 5 | 18 |

The worst case counts one repeat for every answer that does not fit its schema, a second pass of the search, and a second draft. The second company adds 3 calls to a search, for rewrite, grade and read. A question about both companies therefore costs more, and the load test reports it as its own type.

## 9. UI

One Streamlit page with one column (changed in T23: with steps on the right, only the last question could have had them). Each question keeps everything that belongs to it, from top to bottom:

1. **Steps**, as they begin and end, from `graph.stream(..., subgraphs=True)`: input, result and time. The four steps of the search are indented below `research`. The list closes when the answer is there.
2. **Passages** of each search: the queries, then every passage with both scores, the verdict, and kept or dropped.
3. **Answer.** Up to four figures are sentences. More become a table, one row for each line and one column for each year, with the sources below it. Changes get a second table. The lines behind each change follow as a list in both cases.
4. **Spreadsheet** of an answer to download, and to look at on the page: `ui/preview.py` takes what the same code writes into the file. Figures stand on one sheet. Ratios and changes are formulas on them, with the results stored, so that viewers which do not calculate show them too. Text from a report or a question is always written as text, never as a formula.
5. **Sources**, one box for each line of a company: label and value as printed, status, checks, a link to the page in the publisher's PDF, and the table as a picture with the figure marked. If two statements print a line differently, the box shows both and does not call it a wrong sum. Quotes have boxes of their own and are marked as not checked by sums. If a company changed a figure later, a ratio is shown on both values, each with its inputs.
6. **All figures in one spreadsheet**, the companies side by side, at the end of the page and before the first question: `ui/comparison.py` asks the same tools as an answer, so the file and the app always agree, and takes companies, years and lines from the data. It is made on the first click and kept.

- The empty page lists companies and years from the database, one example for each kind of question, and what the app cannot answer. A test asks every example. While a model is still being downloaded, nothing can be asked.
- A question that is sent while another one runs ends that one. It stays on the page with the steps it got to.
- Streamlit scrolls a page with an input to its end and has no setting against it. A short script (`ui/scroll.py`) keeps the title, and later the last question, at the top until the reader scrolls. It watches the size of the page, not a clock. If Streamlit changes how it builds pages, the script does nothing and the page scrolls to its end again.
- Below the steps, `ui/path.py` draws the way of the question through the agent, from the compiled graph and never from a list of its own.
- If the model fails while it writes, the page says so above the answer, with what is shown instead. The log gets the error without the question.
- Pictures of cited tables are kept in memory by the figures marked on them, at most 100. Without this, each new question drew all pictures of the page again.
- Pictures are drawn during ingestion, as lossless WebP, 1.2 MB for all 18 pages. The app needs no PDF for them. Only pages with statements have one: a quote links to its page instead.
- In replay mode a banner says that answers are recorded, each answer is called *Recorded answer*, and a list offers every recorded question, on the first page and below the answers: the five examples, six in which the agent decides something, and the 20 of the evaluation, good answers and bad. The six are not offered with a model, because their labels tell what the recorded answer shows. A typed question is found whatever its capital letters, spaces and end mark, but every word has to be the same, or the answer would be about another company or year. Any other question is refused with a note that it needs a model, without file names. `docker compose up replay` starts it on port 8502, with no Ollama and no download.

## 10. Packaging

| Service | Image | Notes |
|---|---|---|
| `app` | Python slim, 10 direct dependencies, non-root | no Docling, Arelle or PyTorch |
| `ollama` | official image, pinned | models in a named volume, health check |
| `models` | same image, runs once | pulls pinned models, then exits |
| `ingest`, `evaluate` | own build targets, behind Compose profiles; both start from one stage with fonts | 2.4 GB each, not started by default |

- `docker-compose.yml` runs on CPU. `docker-compose.gpu.yml` adds the GPU reservation, and `docker/gpu.env`, copied to `.env`, adds that file to every command. With `-f` on one command only, the next one started Ollama again on the CPU.
- The app does not wait for the models. On a first start the download can take an hour, so the page opens at once and says what is missing. It loads both models when it is opened.
- `OLLAMA_BASE_URL` points to an Ollama on the host, with `docker compose up --no-deps app`. `docker compose up replay` starts the app alone with recorded answers.
- The driver compiles about 100 MB of GPU code for the first answer. In a new container that took over a minute each time, so `CUDA_CACHE_PATH` puts it into the models volume. Measured: the first start about 90 s until the models are ready, every later one 4 s.
- Images are pinned by digest. For models, Ollama offers only the tag, so the ID is compared after the download, and a different one gives a warning.
- The app's port is open to this machine only, Ollama's not at all. Streamlit's usage statistics are turned off.
- The reference machine has no Ollama outside Docker. The host case is tested against an Ollama container that publishes its port on the host.
- Image sizes are measured and written in the README.

## 11. Evaluation and load test

**Extraction.** Tagged facts come from the consolidated primary statements, without extra dimensions. Pairing: statement, period, then normalised label and occurrence, against the row label printed beside the tagged figure in the filing's XHTML. The packages hold labels only for the companies' own extra tags, 21 to 72 per filing, so the label files cannot be used. What does not pair is listed as missing, never matched by value.

Signs are compared as printed in that row. The tagged value follows the definition of its tag, so dividends paid are printed as negative and tagged as positive. This is the case for 138 of the 1,098 figures other than zero.

- **Reading.** Arelle reads the packages. The tagged rows are stored in `evaluation/tagged/`, about 80 KB for each report, so the comparison runs in CI without Arelle, the packages or the internet.
- **Statement.** Each statement has its own tables in the filing. The sheet of the taxonomy that most figures of a table belong to names the statement. A sheet is recognised by a concept only it can have, such as total assets. Tables with extra dimensions are the changes in equity and are left out.
- **Year.** The year of a column is the one most of its figures are tagged for. Opening cash is tagged a year earlier than the column it stands in. Cells over two columns count as two.
- **Result.** 1,160 tagged figures, and all of them found with the right value and sign. With the first parser alone 1,145.

**Questions.** `questions.yaml` holds, for each of the 20 questions, its number in the analyst's table, its kind, whether the reports hold the answer (yes, partly, no), and:

- **Plans.** All plans that count as right. A plan is compared by kind of step, company, line or ratio, and years. The wording of a search topic is free.
- **Figures.** Value as printed, unit, page and source: a checked line of the statements, the text, or calculated from the others by a formula. Only those marked as needed are scored. Where several answers are right, one of a group is enough.
- **Quotes.** The words of the report that the explanation rests on.
- **Rubric.** What 0, 1 and 2 points mean for this question, and traps. A trap gives 0 points.

The tests compare every figure and quote with the database of the app and recalculate every formula, so a typing error in the test cannot pass as an error of the system. The file was finished before the planner of M3 was written. An expected answer changes only if the PDF proves it wrong, with date and reason.

Scoring is by code for figure and page. The explanation gets 0 to 2 points by hand, from a sheet that hides which system wrote an answer. A larger language model that wrote none of the answers scores the same sheet three times as a cross-check. Its points do not count. The baseline runs on the same file.

**Load.** 200 queries from templates, in a fixed mixed order. The first 50 are asked again at 2 and 4 at once, because one slot does the same work at every level and only the waiting changes. Each worker is a thread with a graph and a client of its own, and takes the next query when it has an answer. The store and the reranker are shared, as in the app. The total time that Ollama returns begins when a request arrives, so it includes its queue. Waiting is therefore that total minus loading, reading and writing. Output: one line per query with its steps and calls, and tables. Same settings as the evaluation.

**Bottleneck and optimisation.** The model writes for 70% of the time, one request at a time. On a graphics card Ollama now has two slots: with two people at once the median fell from 10.4 to 3.5 s, alone it stayed the same. Shorter verdicts and leaving out the second draft were measured and rejected. The largest gain left for one person is to let the model point at a sentence instead of copying it. All numbers are in `docs/load-test.md`.

## 12. Where this is most likely to go wrong

| Area | Failure | Guard |
|---|---|---|
| Column headers | values assigned to the wrong year. Sums still add up, so checks do not see it | FY2024 cross-report check, XBRL comparison, a test per table layout |
| Labels shifted by one row | same: sums still add up | XBRL comparison by label |
| Scale | millions read as thousands | missing scale is an error; compare totals across both reports |
| Signs in cash flow | parentheses lost | cash reconciliation rule |
| Plan quality | wrong item or company chosen | closed lists in the schema; plan accuracy measured on its own |
| A sentence from a passage that says something else than its quote | a false statement beside a right page | verifier, and the quote below the answer. On 21 December, 15 of 65 sentences of first drafts broke a check, in 10 of 50 questions used for building |
| VRAM | a model partly on CPU, with latency several times higher. Windows already uses about 1.6 of the 12 GB | start-up check of `ollama ps`, with a warning in the UI; idle GPU memory recorded with every measurement |
| Memory | WSL and Docker see 15.5 of the 32 GB, the WSL default | ingestion and the app are not run at the same time; peak memory is recorded |
| A figure misprinted in the report | an important figure stays unparsed, or is silently repaired | one narrow repair rule, recorded in `marks`; the accounting rules still have to pass |
| Prompt changes | old recordings silently reused | hash key; failing test |

## 13. What to re-test after a change

| Change | Run |
|---|---|
| Number parser, header logic | ingest tests, full re-ingest, extraction comparison |
| Company file | checks for that company, questions using its items |
| A prompt | re-record, graph tests, 20 questions |
| Model or quantisation | everything in evaluation, then the load test |
| Retrieval settings | commentary and combined questions |
| Verifier | verifier tests, all sets of sentences, 20 questions; watch for correct sentences being stopped |

## 14. Tests

| Layer | Covers | LLM |
|---|---|---|
| Unit | number formats, header and scale detection, each accounting rule, each ratio including missing inputs, each verifier check with a passing and a failing case | none |
| Ingest | one saved table per statement layout, with a known bad parse that must trigger the fallback | none |
| Graph | routing for every step type, dependencies, refusal, one retry and no second, one failed step not stopping the rest | replay |
| RAG | filters, second pass, "no evidence" | replay |
| End to end | four questions, one of each main type | replay |
| Boundaries | import rule, no PyTorch in the app image, read-only database | none |

Every bug gets a failing test first, on the step that broke. The failing test is its own commit, the fix is the next one. CI runs all layers without a GPU. How tests tie to requirements is in section 18.

## 15. Debugging

- `python -m tools.trace "question"` prints the run step by step: plan, results, passages with verdicts, rejected sentences and times. With `LLM_MODE=replay` it uses the recorded answers of the model.
- The page shows the same steps below each answer.
- `python -m ingest.run --rules` shows every sum of every statement, and `python -m ingest.parse <report>` the figures as they were read.
- `evaluation/results/answers.jsonl` holds the steps of every scored answer, and `failures.yaml` beside it the cause of each error.
- `Analyst(...).picture().draw_mermaid()` draws the graph as LangGraph knows it.

## 16. Done when

| Part | Criterion |
|---|---|
| Skeleton (Fri) | one hand-checked balance sheet answers one question through Compose and the UI |
| Ingestion (Sat) | one command, same output twice; every fact has a status; extraction table per statement and company exists |
| Graph (Sun) | all five question types run; no figure without its source reaches a final answer in the test set |
| Evaluation (Mon) | 20 questions scored for both systems, failures explained |
| Load (Tue) | 200 queries, bottleneck named from node timings, one optimisation measured before and after |
| Package (Tue) | fresh clone reaches a first answer from the README alone, with and without GPU, and in replay mode |

## 17. Confirmed before approval

Checked on 17 December 2026. Proof: `docs/evidence/T01/` and `docs/evidence/T02/`.

| # | Question | Answer |
|---|---|---|
| 1 | GPU visible in a container; main model and bge-m3 loaded together, fully on the GPU | Yes to both. `qwen3:8b` with 8,192 tokens of context and `bge-m3` use 8.6 of 12 GB, of which 1.7 GB belong to Windows. 58 output tokens per second, no swapping when they are used in turn. The first answer after loading takes about 4 s. In a new container it takes over a minute, unless the driver's compiled GPU code is kept (section 10). Proof: `docs/evidence/T03/` |
| 2 | Text layer, and statements fit the parsing rules | All four have a text layer. The rules did not fit and were corrected in section 5 |
| 3 | MVM's FY2024 ESEF package | Opens, and is also in the filings.xbrl.org index. Its label file covers own tags only, so pairing uses the printed row label (section 11) |
| 4 | Current versions, and calls that still exist | LangGraph 1.3.4, Docling 2.159.1, DuckDB 2.0.1, Streamlit 1.68.0, ONNX Runtime 1.32.0, Ollama 0.40.23. All calls named here work. tokenizers 1.0 has a new interface, but cannot be used: Docling's libraries need an older version, and both share one lock file. 0.23 does the same |
| 5 | MiniLM without PyTorch | Yes: 23 MB, 20 pairs in 0.02 s on the CPU with very short texts, about 0.2 s with real passages |
| 6 | Size of the DuckDB file | About 2 MB, measured with 1,300 made-up facts and 300 passages. Exact search over 300 vectors takes 6 ms |

## 18. Proof: how each requirement is shown to work

A requirement counts as met only when someone else can see that it is. Three parts make that possible.

**1. Tests name their requirement.**

```python
@pytest.mark.req("GR-5")
def test_second_failure_removes_the_sentence(): ...
```

**2. Acceptance cases leave a record.** Each case below is run by a command, which writes a folder such as `docs/evidence/AC-06/`. It holds the proof and a `run.json` with the date, commit, command, configuration and hardware.

**3. One page joins them.** `docs/verification.md` is generated from the requirements, the test results and the evidence folders. Nobody edits it by hand. CI fails if a requirement has neither a test, an evidence folder nor a named manual check once all tasks covering it are done. Until then the page shows it as open, or as in progress if some proof exists.

| Requirement | Test | Proof | Result | Commit |
|---|---|---|---|---|
| GR-5 | `test_writing.py::test_after_two_wrong_sentences…` | AC-06 | passed | `a1b2c3d` |

*(Example row.)*

### Acceptance cases

| ID | Given and when | Then | Proof |
|---|---|---|---|
| AC-01 | ask for a single figure | right value, unit, company, year and page; the source opens | trace, screenshot |
| AC-02 | ask for a ratio | result equals the formula on the shown inputs; each input has a page | trace, screenshot |
| AC-03 | ask what changed and why | every step type runs; causes cite a passage | trace, screen recording |
| AC-04 | ask for something the reports do not cover | refusal with a reason, no figure | trace |
| AC-05 | ask for a figure whose table failed its checks | the answer says it is not available, and why | trace |
| AC-06 | a draft contains an unsupported number | one loop back; if it happens again, the sentence is removed and the user is told | replayed trace, both paths |
| AC-07 | the first search finds nothing relevant | a second, different query; then passages or "no evidence" | replayed trace |
| AC-08 | Docling misreads a table | checks fail, the fallback runs, the better version is kept | ingestion log with both versions |
| AC-09 | a fourth report is added after the first three | only manifest and company config change; unchanged files are skipped | commit diff, ingestion log |
| AC-10 | fresh clone: CPU, GPU and replay mode | first answer by following the README only | terminal log for each |
| AC-11 | 20 questions, agent and baseline | scores by type, each failure explained | results file, report |
| AC-12 | 200 queries | latency per node, bottleneck named, one optimisation before and after | results file, tables |
| AC-13 | inspect the app image and its imports | no XBRL, evaluation or PyTorch code | test, package list |

The questions and what came out are in `docs/evidence/`, one folder for each case. Those of AC-11, with expected answers, are in `evaluation/questions.yaml`.

### Which proof for what

| Behaviour | Proof | Why |
|---|---|---|
| Logic, routing, numbers | test and trace | exact, repeatable, can be compared |
| What the user sees | screenshot, taken by a script | shows layout; cannot prove that a number is right |
| The main flow | one short recording | shows the steps appearing live |
| Speed | results file and table | can be recalculated |

UI behaviour itself is tested with Streamlit's own test tool, without a browser. Screenshots are kept for the few screens in the user guide, because they go out of date with every layout change.

**Final run.** Before the release, the evidence is produced again on the code that is released. What cannot be repeated, such as the first run on unseen sentences or answers scored by hand, is listed with its reason in `docs/evidence/kept.yaml`. After a change only to how an answer is shown (`ui/` and `workbook.py`), the proof made in a browser or by a fresh start is made again; the rest does not depend on it. `python -m tools.verification --final` fails for any other proof that is older than the code.

### User guide

`docs/user-guide.md` has one section per thing a person can do: ask for a figure, ask for a ratio, ask why, read the steps and sources, use replay mode, add a report, run the evaluation, run the load test. Each has the same four parts: what it does, how to operate it, what you should see, and a link to its proof.

## 19. Progress in the repository

- **Commits** are small, each leaves one working step, and they are made when the work is done. Message: requirement and effect, for example `GR-5: loop back once when a figure has no source`.
- **M0** is the first commit and goes straight to `main`, because an empty repository has nothing to merge into. Branches and pull requests start with M1.
- **Milestones** are branches merged through a pull request without squashing, so both the summary and the single steps stay visible. The description says what was added, how to try it, and which acceptance cases now pass.
- **Tags** mark each milestone, so any stage can be checked out.

| Tag | Content | Acceptance cases |
|---|---|---|
| `m0-design` | requirements, design, tasks, manifest, proof of T01 and T02 | |
| `m1-skeleton` | one checked balance sheet, one question, Compose, UI, CI | AC-01 in its simplest form, AC-13 |
| `m2-ingestion` | parsing, checks, fallback, XBRL comparison | AC-08, AC-09 |
| `m3-agent` | graph, subgraph, tools, verifier | AC-01 to AC-07 |
| `m4-evaluation` | UI complete, user guide, 20 questions, baseline | AC-11 |
| `m5-performance` | load test, optimisation | AC-12 |
| `v1.0` | README, all evidence produced again, fresh-clone test | all |
| `v1.1` | no figure of another period, all figures in one spreadsheet, a page that is easier to follow | all again except AC-10 with a model |

**A step is done when** it meets the five conditions at the top of `tasks.md`.

**Limits, so that documentation does not eat the project.** Anything that can be generated is generated. One recording, not one per feature. If time runs short, the recording goes first, then the screenshots beyond AC-01 and AC-02. Tests, traces and `verification.md` stay.

## Sources

1. https://duckdb.org/docs/current/core_extensions/vss
2. https://huggingface.co/Xenova/ms-marco-MiniLM-L-6-v2/tree/main/onnx
3. https://huggingface.co/onnx-community/bge-reranker-v2-m3-ONNX/tree/main/onnx
4. https://docs.liquid.ai/lfm/help/model-license
5. https://docs.langchain.com/oss/python/langgraph/graph-api
6. https://docs.ollama.com/capabilities/structured-outputs
7. https://github.com/ollama/ollama/issues/14645
