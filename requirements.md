# Requirements: Annual Report Analyst

Status: approved 17 December 2026, with changes to TL-2, TL-4, GR-4, ING-5, ING-6 and section 4 after the reports were opened. Version 1.0 is planned for 23 December 2026.
Next document: `design.md`.

## 1. Problem and user

**User.** A credit analyst in a small team, or an auditor, who receives annual reports as PDF and has to answer questions such as "Did operating margin improve, and what does management say caused it?" How they work today, which tools exist and what follows from that is in `docs/users.md`.

**Need.** Every figure must be traceable to a page and must be right. A plausible wrong number is worse than no answer.

**Why not plain RAG.** A question like the one above needs two figures for each year, a calculation, a search of the commentary, and a check that the text agrees with the numbers. One retrieval pass followed by one LLM call does none of the arithmetic and none of the checking. Single-figure lookups do not need an agent, and the graph sends them down a short path.

**Why parse PDFs when XBRL exists.** Listed issuers publish tagged filings, but most annual reports an analyst handles (private companies, subsidiaries, older years) exist only as PDF. ESEF issuers are used here because their tagged filings give an independent answer key to measure PDF extraction against. The chatbot never reads the XBRL.

## 2. Decisions

| ID | Decision | Reason |
|---|---|---|
| D1 | The main graph has five nodes: `plan`, `facts`, `calculate`, `synthesise`, `verify`. The RAG subgraph is called from it. Routing is done by conditional edges. | Each node does one job that can be tested alone. Retrieval is a module of its own, so it is a subgraph and not a sixth node. |
| D2 | Companies: MOL and MVM, FY2024 and FY2025. Fallback for MVM: Magyar Telekom. | Two groups in the same industry can be compared, and four reports can be checked by hand. |
| D3 | The processed data (one DuckDB file with figures, passages and their vectors) is committed. The PDFs are not. | Anyone can start the app and get the same answers without running ingestion. |
| D4 | The statement of changes in equity is out of scope. | It is a matrix, not a list of lines, and needs a parser of its own. |
| D5 | A plain-RAG baseline answers the same question set. | Without a comparison, the benefit of an agent is only a claim. |

Settled in `design.md`: the API question, the vector store, the reranker and its runtime, how figures get into the answer text, and whether to start with one model or two.

## 3. Goals

Every requirement serves one of these goals. `tasks.md` refers to them by number.

| ID | Goal | Requirement |
|---|---|---|
| G01 | Solve a problem analysts really have | Section 1, `docs/users.md` |
| G02 | Find out whether an agent is worth its extra cost here | Section 1, EV-6 |
| G03 | Keep retrieval a module of its own, usable without the rest | RAG-1 to RAG-6 |
| G04 | Make the workflow visible as a graph with one job per node | GR-1 |
| G05 | Let the system choose its own path through the steps | GR-2, GR-5, RAG-4 |
| G06 | Split a question into steps that run and fail independently | GR-1, GR-7 |
| G07 | Keep every intermediate result, so an answer can be explained | GR-3 |
| G08 | Leave lookups and arithmetic to tools, not to the model | TL-1 to TL-6 |
| G09 | Turn PDFs into data that can be trusted, and make new reports easy to add | CO-1 to CO-4, ING-1 to ING-13 |
| G10 | Run on one desktop GPU, with open-source models only | MD-1 to MD-4 |
| G11 | State what a local model costs in quality, and work without one for a demonstration | MD-5, PK-7, WW-2 |
| G12 | Show the user what the agent did and what it found | UI-1 to UI-9 |
| G13 | Run in containers | PK-1 to PK-3 |
| G14 | Start all parts with one command | PK-1, PK-4 |
| G15 | Measure how good the answers and the extracted figures are, and draw conclusions | EV-1 to EV-10 |
| G16 | Know how fast it is, what limits it and what would help | LT-1 to LT-6 |
| G17 | Explain itself to someone who only has the repository | DOC-1, DOC-2 |
| G18 | Give the same results on another machine | PK-5, PK-6, PR-4 |
| G19 | Stay readable and tested | WW-1 to WW-6, PR-1 to PR-3 |

## 4. Corpus

Four English annual reports: two companies, FY2024 and FY2025. Comparative columns also give FY2023 figures.

| Company | LEI | ESEF FY2024 (EN) | ESEF FY2025 (EN) | PDF FY2024 (EN) | PDF FY2025 (EN) |
|---|---|---|---|---|---|
| MOL | 213800R83KX5FQFGXS67 | on filings.xbrl.org [1] | on filings.xbrl.org [1] | listed by MOL [2] | on the Budapest Stock Exchange (BSE) site [3] |
| MVM | 529900ELI5AQ9F74PF85 | on filings.xbrl.org [5]; same file on BSE [4] | on filings.xbrl.org [5]; ZIP on BSE [6] | on BSE [4] | on BSE [6] |
| Magyar Telekom (fallback) | 529900CA1YDA41X76751 | on filings.xbrl.org, 0 errors [7] | on filings.xbrl.org, 0 errors [7] | **not found** | unofficial PDF copy [8] |

MOL and MVM are both energy groups, so cross-company questions are meaningful. Magyar Telekom has the cleaner XBRL record, but its financial reports page links only the ESEF ZIP for the annual report [9], and the chatbot needs a PDF.

- **CO-1** Gate, before any ingestion code: all four PDFs and all four ESEF packages are downloaded, opened and checksummed. If an MVM file fails, switch to Magyar Telekom the same day.
- **CO-2** Sources are listed in a manifest: URL, SHA-256, company, fiscal year, page ranges for each statement, for management commentary and for the notes to the accounts. No page is listed twice.
- **CO-3** Only the pages in the manifest are parsed. In MOL's FY2025 report the sustainability statement starts on printed page 49 and the financial statements on printed page 195 [3]; the pages between are not in scope.
- **CO-4** ESEF packages are stored locally after the first download. filings.xbrl.org timed out repeatedly on 17 December, so evaluation must not depend on it being up.

**In scope:** consolidated income statement, other comprehensive income, balance sheet, cash flow statement, management commentary. English only.
**In scope as text only:** the notes to the accounts. They are searched and quoted, but no sum checks their figures (ING-8, UI-9).
**Out of scope:** parent-company statements, sustainability statements, changes in equity, forecasts, investment advice, user uploads.

## 5. Ingestion (capped at two days)

- **ING-1** Docling converts the selected pages on CPU and returns tables and text with page and bounding box.
- **ING-2** Each table cell that holds a figure becomes one typed fact: company, report year, statement, label as printed, canonical line item, period, value, currency, scale, sign as printed, PDF page, printed page, bounding box, parser, status.
- **ING-3** Numbers are normalised by code, not by an LLM: parentheses and minus variants, thousands separators, dashes for nil, scale taken from the table header, note-reference columns dropped.
- **ING-4** Canonical line items come from a hand-reviewed mapping table of 32 items. Unmapped lines are kept under their printed label.
- **ING-5** Accounting checks: subtotals; assets = liabilities + equity; a cash reconciliation written per company, because the statements differ (MOL counts exchange differences as part of the change and lists overdrafts separately); FY2024 figures against the FY2024 column in the FY2025 report.
- **ING-6** Status rules:

  | Status | Meaning | Use |
  |---|---|---|
  | `validated` | covered by at least one check and passed all that cover it | answers and ratios |
  | `unchecked` | no check covers it (for example, earnings per share) | shown with a warning, never used in ratios |
  | `restated` | differs from the later report's comparative column, and both reports pass their own checks | both values shown with both pages; in ratios, the later report's value |
  | `failed` | a check failed after the fallback | never shown as fact |

  A check between two statements is an exception: if the two values differ, but each passes the sums of its own statement and both parsers read it alike, the company printed both. They keep their status, and the difference is reported.

- **ING-7** A table that fails is parsed again with pdfplumber on the same region. The result that passes more checks is kept, on a tie the one with fewer labels in doubt, and the parser used is recorded.
- **ING-8** Facts go to DuckDB. Commentary and notes go as chunks to an embedded vector store with bge-m3 embeddings, with page numbers kept and marked as one or the other. No separate database service.
- **ING-9** Ingestion is one command, gives the same output on repeat runs, and writes a report: facts per statement, check results, fallbacks used, seconds per stage.
- **ING-10** At the end of day two ingestion work stops. Tables that still fail stay `failed`, and the README lists them.
- **ING-11** Adding a report means adding a manifest entry and, for a new company, a mapping and subtotal config. No code changes. Only new or changed files are processed. The README states how long one new report took to add.
- **ING-12** When a sum fails, the report names each figure that would make it fit if digits had been cut off at its end. This is a hint for a person. The figure is not changed and stays `failed`.
- **ING-13** Every statement is read by both parsers, and each line where they disagree is listed. Sums cannot notice two labels that were swapped.

## 6. Main graph

- **GR-1** Five nodes plus the RAG subgraph, per D1. A sixth node needs a decision of its own.

  | Node | Job | LLM |
  |---|---|---|
  | `plan` | classify the question; split it into typed steps (`fact`, `ratio`, `change`, `calculation`, `narrative`), or reject it as out of scope | yes |
  | `facts` | run `fact` steps with `lookup_fact`, including the inputs a ratio needs | no |
  | `calculate` | run `ratio` steps with `compute_ratio`, `change` steps with `explain_change` and `calculation` steps with `work_out` | no |
  | `synthesise` | write the answer from collected results only | yes |
  | `verify` | check figures and citations | no |
  | `research` (subgraph) | run `narrative` steps | yes |

- **GR-2** Conditional edges: after `plan`, and after each step, go to the node for the next open step, or to `synthesise` when none is left; after `plan`, go straight to a refusal when out of scope; after `verify`, finish or loop back.
- **GR-3** State is typed and holds the question, plan, per-step results, retrieved chunks with scores, draft, verification result, loop count and per-node timings.
- **GR-4** `verify` is code. Every figure in the answer must match one of: a `validated` fact after rounding, an `unchecked` or `restated` fact shown with that label, a ratio tool result, or a number printed in a cited chunk. A `failed` fact never passes. Years, page numbers and list numbering are exempt. Every cited page must belong to a fact or chunk used in the answer.
- **GR-5** A failed check loops back once, with the failing figures named. If it fails again, the unsupported sentence is removed and the user is told. If its quote is in the report, the quote stands in its place, in quotation marks, and the answer says so.
- **GR-6** A step with no result is reported as missing. The answer never fills the gap. A figure for a part of a year is refused with the reason. If a month may be the time of an event, the answer says that its figures are for full years, and an amount in another currency is named as missing.
- **GR-7** Each step declares what it depends on, runs on its own and stores its own result. One failed step does not stop the others.

## 7. RAG subgraph

- **RAG-1** Separate module with its own state and tests; it runs without the main graph.
- **RAG-2** Steps: rewrite → retrieve → rerank → grade → (re-retrieve once, or return).
- **RAG-3** Company and fiscal year from the plan are applied as filters before similarity search.
- **RAG-4** Re-retrieval happens at most once, with a changed query. If the second pass also finds nothing relevant, it returns "no evidence".
- **RAG-5** Returns chunks with text, page, retrieval score, rerank score and grade.
- **RAG-6** The search joins two rankings: by meaning (vectors) and by exact words (BM25). Neither needs a service of its own.

## 8. Tools

- **TL-1** `lookup_fact`: company, line item, period → value, unit, page, status.
- **TL-2** `compute_ratio`: ratio name, company, period(s) → result, formula, inputs with pages. Accepts `validated` and `restated` inputs. With a restated input, all inputs come from the later report, and the result on the original figures is returned beside it. Ratios: operating margin, net margin, current ratio, quick ratio, debt to equity, liabilities to equity, return on closing equity, operating cash flow to operating profit, EBITDA, EBITDA margin, net debt, net debt to EBITDA, EBITDA to interest paid (MOL's statements do not print interest expense), effective tax rate, free cash flow, total debt, equity ratio, working capital, net finance result. EBITDA is operating profit plus depreciation and amortisation; free cash flow is operating cash flow minus capital expenditure; net debt is long-term and short-term borrowings minus cash. The definition is shown with the result, because companies define both differently.
- **TL-3** `search_reports`: the RAG subgraph.
- **TL-4** If an input is missing, `unchecked` or `failed`, the tool returns an error naming it. The LLM never calculates.
- **TL-5** `explain_change`: company, result line or ratio, two years → the lines that make up the result, sorted by how much each one moved it, with pages. The lines come from the structure used for the accounting checks, and their changes add up exactly to the change of the result. Both years come from the same report. The growth from year to year comes with it. It runs in `calculate`, so no node is added.
- **TL-6** `work_out`: adds, subtracts and divides any lines of the statements, also of several companies or years. The LLM only picks the lines and says which are added, taken away or divided by. The answer shows the formula and every line with its value and page. If a part is not a line, nothing is calculated, and the text is searched for that part. The average of an amount over years is worked out by code, never by the model.

## 9. Answers and UI

- **UI-1** Streamlit chat. Every figure and every claim from commentary carries company, fiscal year and PDF page.
- **UI-2** Live view of the steps: plan, node running, tool inputs and results, verification outcome, time per node, including the steps inside the subgraph.
- **UI-3** RAG panel: rewritten query, chunks with scores, which were kept and which were dropped.
- **UI-4** Ratio answers show formula and inputs.
- **UI-5** The cited table region is shown as an image.
- **UI-6** An answer can be downloaded as a spreadsheet: every figure with company, year, page and status, and ratios as formulas on those figures. The page shows the same tables. All figures of all companies can be downloaded side by side in one file, without a model.
- **UI-7** Each source links to its page in the original PDF on the publisher's site.
- **UI-8** Before the first question, the page names the companies and years it knows, shows one example for each kind of question, and says what it cannot answer. It opens at its top, and an answer begins in sight.
- **UI-9** A figure quoted from a passage is marked as quoted and not checked by sums, so it cannot be mistaken for a checked one.

## 10. Models and hardware

Reference machine: RTX 3060 12 GB, 32 GB RAM, i5-13500, Windows with WSL2 and Docker.

- **MD-1** Main LLM: 7–8B instruct, 4-bit, in Ollama. Published rankings disagree, so the choice is made by a short test on this project's own prompts: valid plan JSON, figures copied correctly, tokens per second. Candidates, all Apache 2.0: `qwen3:8b`, `granite4.2:8b`, `ministral-3:8b`.
- **MD-2** A 1–3B model for rewrite and grading is kept only if it matches the main model on a small labelled set. A second model costs VRAM and can force model swapping.
- **MD-3** Every model used at query time stays loaded together on the GPU, with no CPU offload in `ollama ps`. Context length and `OLLAMA_NUM_PARALLEL` are pinned, not left at defaults.
- **MD-4** Embeddings run through Ollama. The reranker runs in the app process, because no official rerank endpoint was found in Ollama, and it must not pull PyTorch into the app image.
- **MD-5** The README states what was given up against a hosted frontier model: quality, context, concurrency, latency; and what was gained: cost, data staying local, repeatability.

## 11. Packaging and reproducibility

- **PK-1** `docker compose up` works on a machine without an NVIDIA GPU, using `docker-compose.yml`. GPU reservation lives in `docker-compose.gpu.yml`. One line in `.env` adds it to every command, so that no command starts Ollama again without the GPU. A reservation in the default file makes Compose fail on any host without the NVIDIA runtime.
- **PK-2** One environment variable points the app at an Ollama already running on the host.
- **PK-3** Ingestion and evaluation dependencies (Docling, Arelle, pdfplumber) are in separate build targets. The app image contains none of them.
- **PK-4** Models are pulled by an init step into a named volume. The README gives download and image sizes as measured.
- **PK-5** Pinned: Python lock file, base image digests, model tags with digests, PDF checksums, temperature 0 and fixed seeds.
- **PK-6** A fresh clone on a clean Docker state reaches a first answer using only the README. Tested once before the release.
- **PK-7** Replay mode: with one environment variable set, the app answers the evaluation questions from recorded LLM responses, with no model download and no GPU. The UI labels these answers as recorded. No published result comes from this mode.

## 12. Evaluation

**Layer 1: extraction against XBRL**

- **EV-1** Ground truth: facts tagged in the consolidated primary statements, read with Arelle. If Arelle costs more than two hours, use the xBRL-JSON files that filings.xbrl.org publishes with each filing.
- **EV-2** Extracted and tagged facts are paired by statement, period and label, never by value. Pairing by value would hide the errors being measured.
- **EV-3** Reported per statement and company, before and after the fallback: coverage, exact-value accuracy, sign errors, scale errors. Every mismatch is checked by hand against the PDF and classed as extraction error, tagging error or presentation difference.

**Layer 2: questions and answers**

- **EV-4** 20 questions: 5 single figure, 5 ratio or comparison, 4 commentary, 3 combined ("what changed and why"), 3 that are probably not in the reports. The kind is the one the author of the question gave. Whether the reports hold the answer is decided from the PDFs, as yes, partly or no. At least 3 of the 20 have no answer in the reports, and the right answer says so.
- **EV-5** The questions come from outside the project: the 20 are chosen from `evaluation/analyst_questions.md` by a rule fixed beforehand. Expected answers are written from the PDFs. Both are committed before any prompt tuning.
- **EV-6** The plain-RAG baseline (one retrieval, one LLM call, same models) answers the same 20 questions.
- **EV-7** Scores per question: figure correct (code), page correct (code), explanation (0–2, by hand against a written rubric, from a sheet that hides which system wrote an answer). The local 8B model does not grade its own output, because that is weak evidence. As a cross-check, a larger language model that wrote none of the answers scores the same sheet three times. Its points do not count, and the report names every difference.
- **EV-8** Results are reported as counts, not only percentages, with failures listed and explained. Twenty questions show failure types; they do not support fine comparisons. Both systems run three times, because equal requests do not always give equal answers; questions whose score changes between runs are named.
- **EV-9** The report ends with conclusions: what the system does reliably, what it does not, whether the agent is worth its latency compared with the baseline, and what should change next.
- **EV-10** Checking time: a person checks ten figures against the PDF, five with the links and pictures of the product and five with the PDF alone. Both times are reported, with the number of people who did it.

## 13. Load test

- **LT-1** 200 queries on the reference machine in the evaluated configuration. The higher levels of LT-3 repeat the first 50. At 50 queries, p99 is simply the slowest one.
- **LT-2** Queries are distinct (templates over company, year, line item and topic) so caching does not flatter the result. Warm-up queries are excluded.
- **LT-3** Runs at concurrency 1, then at two higher levels. Service time and queueing time are reported separately.
- **LT-4** Metrics: p50, p95, p99, maximum, error count, throughput, time to first token; the same per node and per question type; GPU memory and utilisation.
- **LT-5** The bottleneck is named from per-node timings. One or two optimisations are proposed, and at least one is implemented. Changes are applied one at a time and measured on the same queries, with the 20-question score re-run to show whether quality changed.
- **LT-6** Ingestion time is a separate table: seconds per page and per stage.

## 14. Testing, proof and way of working

- **WW-1** Every fix starts with a failing test.
- **WW-2** LLM-dependent tests replay recorded responses, so they are repeatable and run without Ollama. The test targets the step that broke, not the final wording.
- **WW-3** Unit tests concentrate on number parsing, accounting checks, ratio tool, routing and verifier.
- **WW-4** A test fails if app code imports the XBRL or evaluation package.
- **WW-5** CI runs lint, types and tests without a GPU.
- **WW-6** Work is committed in small steps as it is finished. Milestones are merged without squashing and tagged, so the progress can be followed.
- **PR-1** Every requirement is tied to a test, an acceptance case with stored proof, or a named manual check. CI fails if one has none.
- **PR-2** Acceptance cases are run by a command and store their proof with date, commit, command, configuration and hardware.
- **PR-3** A generated page lists every requirement with its test, proof and result.
- **PR-4** All proof is produced again on the released code. What is not repeated is listed with its reason (`docs/evidence/kept.yaml`). A change only to how an answer is shown concerns the proof made on the page.
- **DOC-2** A user guide covers everything a person can do: what it does, how to operate it, what to expect, and where the proof is.
- **DOC-1** README in English, opening with a short Hungarian summary: what it does, main results, how to start it. Contents: problem, architecture diagram, design decisions and trade-offs, evaluation and load results, known limits, run instructions.

## 15. Schedule

The steps behind each day, with their tests and proof, are in `tasks.md`.

| Day | Work | Done when |
|---|---|---|
| Thu 17 | Machine setup, corpus gate, design.md | GPU visible in a container, eight files checksummed, design approved |
| Fri 18 | Walking skeleton; ingestion day 1; model test | one hand-checked balance sheet answers one question through Compose and the UI |
| Sat 19 | Ingestion day 2, XBRL comparison | extraction table exists; ingestion stops |
| Sun 20 | Graph, subgraph, tools, verifier | all question types run end to end |
| Mon 21 | UI, evaluation, baseline | first full evaluation run |
| Tue 22 | Load test, optimisation, README, clean-clone test | ready to release |
| Wed 23 | Buffer, release | `v1.0` is tagged |

If time runs short, cut in this order: the screen recording, MD-2 (use one model), ING-7 (leave tables `failed`), the third concurrency level in LT-3, Arelle (use xBRL-JSON). Not cut: the verifier, the baseline, the clean-clone test.

## 16. Risks

| Risk | Response |
|---|---|
| Ingestion takes the time the graph needs | Skeleton on Friday before ingestion; hard stop on Saturday |
| Models do not fit together in 12 GB | MD-3 is measured on Friday; drop the small model first |
| Subtotal checks need per-company structure | Structure is written by hand in config, not inferred |
| Reports print slightly different values for the same item in different places | `verify` allows rounding differences only; real conflicts show both values and pages |
| A user has no GPU | PK-1, PK-7, plus a documented smaller model, with a note that published results apply to the reference machine only |

## 17. Sources, checked 17 December 2026

1. https://filings.xbrl.org/entity/213800R83KX5FQFGXS67
2. MOL notice of 24 April 2025 listing the FY2024 downloads: https://biznes.pap.pl/download/attachment/51417581/DOC.20250424.51417581.zal01_22_MOL_annual_reports_20250524_eng.pdf
3. https://www.bse.hu/newkibdata/129436921/MOL_2025_Integrated%20Annual%20report_ENG.pdf
4. https://bet.hu/site/newkib/en/2025.04./MVM_Integrated_Annual_Report_2024_129246666
5. https://filings.xbrl.org/ (index, filtered to Hungary)
6. https://bet.hu/site/newkib/en/2026.04./MVM_consolidated_and_standalone_financial_statements_2025_129451475
7. https://filings.xbrl.org/entity/529900CA1YDA41X76751 and the API record for the same LEI
8. https://www.telekom.hu/rolunk/static/sw/file/Fenntarthatosagi_jelentes_2025_en.pdf
9. https://www.telekom.hu/about_us/investor_relations/financial
