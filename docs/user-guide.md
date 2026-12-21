# User guide

One section for each thing a person can do. It grows with the project.

## Start it

**What it does.** One command starts the app and Ollama in containers. The first start also downloads the models, 6.4 GB. They stay in a Docker volume.

**How to operate it.** You need Docker with Compose. Choose one:

| You have | Command |
|---|---|
| any machine | `docker compose up` |
| an NVIDIA GPU with 12 GB | `cp docker/gpu.env .env` once, then `docker compose up`. All other commands in this guide then use the GPU too |
| Ollama on this machine already, with both models | `OLLAMA_BASE_URL=http://host.docker.internal:11434 docker compose up --no-deps app` |
| no wish to download models | `LLM_MODE=replay docker compose up --no-deps app` |

Then open <http://localhost:8501>. If the port is taken, put `APP_PORT=8502` before the command. `docker compose down` stops everything and keeps the models.

On Linux, Ollama on the host has to accept connections from containers: start it with `OLLAMA_HOST=0.0.0.0`, and mind that other machines in the network can then reach it too.

**What you should see.** The page opens at once. While models are missing it names them, then it loads them and says whether they run on the GPU. On a GPU the very first start needs about a minute and a half for this, later ones a few seconds. Without a GPU it works, but a long answer takes much longer.

**Proof.** [All ways to start, with times](evidence/T07/start.txt).

## Ask for a figure

**What it does.** Splits the question into steps, looks up 32 lines of the balance sheets, income statements and cash flow statements of MOL and MVM for 2023 to 2025, calculates ratios and changes from them, and answers in sentences. It can compare companies and years. It also searches the text of the reports and says what they state, with a quote and the page.

**How to operate it.** Click one of the five examples on the empty page, or type a question, such as *What were MOL's total assets in 2025?* The empty page also lists the companies and years, and what the app cannot answer.

**What you should see.** First the steps as they begin and finish, each with its time. When the answer is there, the list closes. Click *Done in …* to open it again, also for earlier questions. If you send a question while another one is running, the running one stops, and its steps so far stay on the page.

| Step | What it did |
|---|---|
| plan | which figures, ratios, changes and searches are needed, or why the question cannot be answered |
| facts | the figures found, or what is missing |
| calculate | the ratio or the change, or which figure stands in the way |
| research | what was searched for, how many passages answer the question, and their pages. Its own four steps stand above it: rewrite (the words searched for), retrieve (the closest passages), rerank (the best eight), grade (which of them answer) |
| synthesise | which statements about the figures answer the question, and whether the passages state what you ask |
| verify | whether every quote is in its passage, and whether the quote supports the sentence: number, year, sign, unit, direction, cause. If not, the sentence is written again once. Then the quote itself is shown, or nothing |

Then the answer. It begins with what answers the question, such as *No. MVM's equity was higher than its total debt in 2025.* Every figure follows with the name of the line as printed, currency, report and page. If your question takes something for granted that is not so, the answer says it: *That is not so: MOL's operating cash flow rose from 2024 to 2025.* If the app has only a similar figure, or you ask for an average, it says that it has no figure for exactly this.

More than four figures come as a table with a column for each year, changes in a second one, and the sources below.

Below the answer, each line opens its source: the figure as printed, its status, the sums it was checked with, a link that opens the publisher's PDF at that page, and a picture of the table with the figure marked. Each sentence from the text opens its quote. If a company changed a figure in its next report, the answer gives the newer value and says what was published first.

If you name no year, the latest is taken. A company or a year without a report is named in the answer. Without a figure for any year you asked for, for a quarter, or if it is unclear which company you mean, the app says so and gives no figure.

### Searches in the text

Ask for something that is in the commentary or the notes, for example *What legal disputes does MOL report in 2024?* The app searches the reports of the company and the years of your question, and a model judges every passage it finds. If none of them answers, in any of the years, it searches once more with other words. Then the answer has one of these forms:

- usually up to three sentences with their pages. They are marked, because no sum checks the numbers in them. In quotation marks, they are the words of the report
- "These passages answer only a part of this"
- "I found no passage in MOL's reports that answers what you ask", with the closest pages
- "I found nothing about this"

A row of a table in quotation marks stands there because the app could not say for sure what each number is, or because the sentence about it was wrong twice. The lines printed above the table come with it. A number can still be without its unit if the table began on an earlier page.

Read the pages before you rely on them. In a test with 20 new questions, the search found the right page for all 10 that the reports answer. For the other 10, it said "nothing found" only 3 times and otherwise named pages that come close.

To see why a passage was used or not, open *Passages for …* above the answer. It shows every passage the search module judged, with two scores and the verdict: *answers* is kept, *same subject* and *unrelated* are dropped. Similarity says how close the meaning is, the reranker how well the passage fits the question. Compare the scores only within one search.

### Take the answer into a spreadsheet

*Download as a spreadsheet* below an answer gives an `.xlsx` file. *Figures* has every figure with company, year, unit, report, page, status and link. *Calculations* has the ratios and changes as formulas on these figures, so you can follow them, or change a figure and see the effect. Quotes stand on a sheet of their own, marked as not checked by sums. If a company changed a figure later, the sheet says which value came first.

### Ratios and changes

| Ask for | For example | You get |
|---|---|---|
| a ratio | *MVM net debt 2025* | the result, its formula, and the pages of all inputs |
| a change | *How did MOL's operating profit change in 2025?* | the change, in percent too, and the five lines with the largest effect. The source below the answer lists all of them |
| a change of a ratio | *Did MOL's net debt go up or down in 2025?* | the same, with the lines behind it where the ratio is an amount |
| a longer period | *MOL trade payables since 2023* | every year, then from end to end |

The ratios: operating margin, net margin, current ratio, quick ratio, debt to equity, liabilities to equity, return on equity, operating cash flow to operating profit, effective tax rate, EBITDA, EBITDA margin, net debt, net debt to EBITDA, EBITDA to interest paid, free cash flow, total debt, equity ratio, working capital, and net finance result. The formulas are in `src/analyst/ratios.py`. Companies define some of them differently, so read the formula in the answer before you compare it with a figure from elsewhere.

Sentences below the answer tell you what the figure alone does not:

- what a line has in it that the other company's may not, such as leases in MOL's debt
- that a company changed its figures between two years, so that they are not fully comparable
- which figure is missing or did not pass its checks. Then there is no ratio, because the app never estimates

What the list does not have, such as gross margin or interest cover on EBIT, is searched for in the text and not replaced by something similar.

**Proof.** [Ratios and changes against calculations made by hand](evidence/T19/calculations.md), `tests/unit/test_tools.py`, `tests/graph/test_graph.py`, `tests/ui/`, `tests/unit/test_workbook.py`, and three questions asked in a real browser: [a figure](evidence/AC-01/page.png), [a ratio](evidence/AC-02-page/page.png) and [a change with its reason](evidence/T23/page.png).

## Check the code

**What it does.** Runs lint, type check, all tests and the proof check, with the same locked versions as CI. It needs no GPU, no model and no downloaded reports.

**How to operate it.** Install [uv](https://docs.astral.sh/uv/getting-started/installation/), then run:

```bash
make check
```

**What you should see.** No error, and `passed` in the last line of the tests. Tests that need the downloaded reports are skipped if `data/raw/` is empty.

**Proof.** The CI run on each pull request.

## Read the 20 test questions

**What it does.** Lists the questions the system is tested with, whether the reports hold the answer, and the figures that are scored, with their PDF pages. Use it to check the expected answers against the reports.

**How to operate it.** In the repository folder:

```bash
uv run python -m evaluation.questions
```

**What you should see.** A table with 20 rows. The rubric for explanations, the traps and the quotes are in `evaluation/questions.yaml`. Where the questions come from is in `evaluation/analyst_questions.md`.

**Proof.** [The list](evidence/T17/questions.md) and `tests/evaluation/test_questions.py`.

## See the steps of an answer without the page

**What it does.** Prints what each node does for a question, and the answer.

**How to operate it.** Any number of questions, each in quotes:

```bash
uv run python -m tools.trace "What was OMV's revenue in 2024?" "cash MOL"
```

**What you should see.** One line for each node, then the answer or the reason for a refusal.

**Proof.** [Questions the reports do not cover](evidence/AC-04/refusals.txt).

## Check the calculations

**What it does.** Compares every ratio, 12 changes of lines and 20 changes of ratios with results worked out by hand from the PDF files. They are in `tests/by_hand/calculations.yaml`, each with its calculation.

**How to operate it.**

```bash
uv run python -m evaluation.calculations
```

**What you should see.** `different: 0` in the first line, then a table with both results.

**Proof.** [The table](evidence/T19/calculations.md).

## Compare plans

**What it does.** Plans the 20 questions and compares each plan with the expected ones. Nothing is looked up, so it shows only whether the system takes the right steps.

**How to operate it.** `building` instead of `evaluation` takes the questions the planner was built with:

```bash
uv run python -m evaluation.plans evaluation
```

With `LLM_MODE=replay` it uses the recorded answers and needs no model.

**What you should see.** How many plans are right, how many miss nothing, how many search more than once, the time in the model, and a table with every plan. It takes about a minute on an RTX 3060.

**Proof.** `tests/evaluation/test_plan_comparison.py`, [the 20 plans when the planner was finished](evidence/T18/plans.md), and [with the lines and ratios added since](evidence/T19-plans/plans.md).

## Set the model

**What it does.** All access to the language model goes through one client. It reads its settings from environment variables:

| Variable | Default | Meaning |
|---|---|---|
| `LLM_MODE` | `live` | `live` asks Ollama, `record` also stores each response, `replay` reads stored responses and needs no model |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | where Ollama runs |
| `LLM_MODEL` | `qwen3:8b` | model tag |
| `LLM_CONTEXT` | `8192` | context length in tokens |
| `LLM_MAX_TOKENS` | `1024` | longest answer in tokens |
| `LLM_SEED` | `7` | fixed seed |
| `LLM_TIMEOUT` | `300` | seconds to wait for an answer |
| `LLM_RECORDINGS` | `tests/recordings` | folder of the stored responses |

**How to operate it.** Set a variable before the command, for example `LLM_MODE=replay`.

**What you should see.** In replay mode, a request that was never recorded, or that has changed since, stops with a message that names the prompt. It is never answered from an old recording.

**Record again.** Tests that use the real model replay by default. After a change of prompt, start Ollama and run the tests that failed once in record mode, then commit the new files in `tests/recordings/`:

```bash
LLM_MODE=record uv run pytest -k real_model
```

**Proof.** `tests/unit/test_llm.py`, and [a run against the real model](evidence/T06/live.txt).

## Compare models

**What it does.** Gives every model the same 11 planning and 6 writing tasks three times, and counts the right ones. The tasks and the rule for choosing are in `evaluation/model_test.yaml`.

**How to operate it.** The models must be downloaded, and `OLLAMA_BASE_URL` must point to an Ollama that runs them:

```bash
uv run python -m evaluation.models qwen3:8b
```

**What you should see.** One table row for each model, then every answer marked `ok` or `FAIL`, with the reason. It takes about a minute for each model on an RTX 3060.

**Proof.** `tests/unit/test_models.py`, and [the comparison the choice rests on](evidence/T09/models.txt).

## Read the statements of the reports

**What it does.** Reads the pages named in `ingest/manifest.yaml`, and turns every figure into a record with label, year, value, unit, page and position. Nothing is stored yet, the result is printed.

**How to operate it.** The PDFs must be in `data/raw/`, under the names in the manifest; the command in the next section downloads them. Docling is installed only for this step, about 1 GB without GPU libraries:

```bash
uv sync --group parse
```

```bash
uv run --no-sync python -m ingest.parse
```

Add the id of a report, such as `mol-2025`, to read only that one, and `--sample 20` to get 20 random figures to compare with the PDF.

**What you should see.** One line for each statement with the number of figures and problems, and each problem with its page. All four reports take about 90 seconds and give 1,152 figures. Four statements have problems: there the table was misread, and the program says so instead of guessing. The next section repairs them.

**Proof.** `tests/ingest/test_parse.py`, and [the output for all four reports](evidence/T11/facts.txt).

## Build the data, or add a report

**What it does.** One command downloads the reports, reads every statement with two parsers, recalculates every total, cuts commentary and notes into passages, gives these their embeddings, writes everything to `data/analyst.duckdb`, and draws the pages with statements as pictures into `data/pages/`. Where the first parser made a mistake, the version with more correct sums is kept. The finished file is in the repository, so this is only needed for a new report. Each figure gets a status:

| Status | Meaning |
|---|---|
| `validated` | at least one sum covers it, and all of them are right |
| `restated` | the same, but the next report gives another value for that year |
| `unchecked` | no sum covers it, such as earnings per share |
| `failed` | a sum is wrong, the label may belong to another line, or two statements differ and the parsers do not agree on the figure |

A company sometimes prints two values for the same line in two statements, such as depreciation with and without discontinued operations. If each fits the sums of its own statement and both parsers read it the same way, both stay `validated`, and the report lists the difference.

**How to operate it.** Docker is enough. The image takes 2.4 GB, and Docling downloads 500 MB of its own models on the first run. On a machine with an NVIDIA GPU, `.env` has to be there, as described under [Start it](#start-it). Otherwise this command starts Ollama again on the CPU.

```bash
docker compose run --rm ingest
```

| You want | Do this |
|---|---|
| add a report | add an entry to `ingest/manifest.yaml`: link, checksum, size, and the pages of statements, commentary and notes; then run the command |
| add a company | also write `ingest/companies/<company>.yaml`: how its statements add up, and which line is which item, and what a line has in it that other companies show elsewhere (`remarks`). The app takes companies and years from the data |
| read everything again, after a change of the program | add `--all` |
| see every sum that was right | add `--rules` |
| use the new data in the app | `docker compose up --build` |

It also works without Docker, after `uv sync --group parse`, with `uv run --no-sync python -m ingest.run` and `OLLAMA_BASE_URL` set. Docling then uses the fonts of your machine, which can change what it recognises in reports that do not contain their fonts.

**What you should see.** One line for each report and stage while it runs, then a report: one row for each statement, every sum that is wrong or impossible, every line printed differently in two statements, every figure that changed between two reports, the figures that no sum covers, the tables that had to be read again, and the seconds of each stage. Reports that have not changed are skipped. If a sum would fit with more digits at the end of one figure, that figure is named. Nothing is corrected.

All four reports take about 4 minutes with a GPU for the embeddings, one new report about a minute. Of 1,160 figures, 1,132 pass, 28 are unchecked and none fails. Four tables had to be read again.

**Proof.** `tests/ingest/test_run.py`, `tests/ingest/test_check.py`, `tests/ingest/test_fallback.py`, [the fourth report added to three](evidence/AC-09/adding.md), and [every sum and every second reading](evidence/AC-08/reading.md). [With one parser alone](evidence/T12/checks.md), 8 figures failed and 8 were missing.

## Compare the figures with the official data

**What it does.** The companies also publish their statements with a machine-readable tag on every figure (XBRL). This compares each figure in the database with the tagged one. Pairs are found by statement, label and year, never by the value, so a figure under the wrong label counts as an error. The app never uses these tags.

**How to operate it.**

```bash
docker compose run --rm evaluate evaluation.extraction
```

Add `--first-reading` to see what the first parser alone would have given; this reads the PDFs again and takes about two minutes. The tagged figures are in `evaluation/tagged/`. For a new report, `docker compose run --rm evaluate evaluation.xbrl` downloads its package and reads it.

**What you should see.** A line for each statement and company with the figures found, right, wrong, with the wrong sign or scale, and missing, then every figure that is not right. Of 1,160 figures, all are right. With the first parser alone, 1 is wrong and 14 are missing.

**Proof.** `tests/evaluation/test_extraction.py`, [the comparison](evidence/T16/comparison.md), [the cause of every difference](evidence/T16/causes.md), and [a report the program had never seen](evidence/T16/unseen.md).

## Test the search

**What it does.** Runs ten searches whose right pages were written down beforehand. This is a test of the search alone. The next section tests what the app makes of it.

**How to operate it.** It needs an Ollama that can be reached from the command line, with the model `bge-m3`:

```bash
OLLAMA_BASE_URL=http://localhost:11434 uv run python -m evaluation.search
```

**What you should see.** A table with the place of the first fitting passage for each question, by meaning alone and with both rankings, and the number of questions with a fitting passage among the first 20. The searches are in `evaluation/search_test.yaml`.

**Proof.** `tests/ingest/test_chunk.py`, `tests/rag/test_search.py`, and [the ten searches](evidence/T14/searches.md).

## Test the search module

**What it does.** Runs labelled searches through the whole module: search, rerank, judge, and a second pass if nothing fits. It compares rerankers, or language models, on the same searches. Some have no answer in the reports, and the right result is to say so. The module can also be asked directly, with a question, a company and the years:

```bash
OLLAMA_BASE_URL=http://localhost:11434 uv run python -m analyst.rag "Does MOL hold any cryptocurrencies?" MOL 2025
```

**How to operate it.** It needs the reranker, which `make reranker` downloads (23 MB), and an Ollama with the models named:

```bash
make reranker
```

```bash
OLLAMA_BASE_URL=http://localhost:11434 uv run python -m evaluation.passages models qwen3:8b
```

If the app is running, stop it first with `docker compose stop app`. An open page loads its own model again every five seconds, which pushes the model being tested out of the graphics memory. The times would then be far too long.

**What you should see.** A table with one row for each model: how many searches kept a passage that answers, how often it rightly said that there is nothing, how many of the passages kept are right, and the time.

**Proof.** `tests/rag/test_subgraph.py`, `tests/graph/test_research.py`, and [the models](evidence/T20/models.md), [the rerankers](evidence/T20-rerankers/rerankers.md), and [two searches with a second pass](evidence/AC-07/traces.md).

## See what is proven

**What it does.** `docs/verification.md` lists every requirement with its task, tests, stored proof and result. A requirement is called *passed* only when every task covering it is done and the proof is there.

**How to operate it.** Open [verification.md](verification.md), pick a row and follow the link to the proof. To write the page again after a change:

```bash
make page
```

To run a command and keep its output as proof:

```bash
uv run python -m tools.evidence AC-00 --req XX-1 -- <command>
```

**What you should see.** A folder under `docs/evidence/` with the output and a `run.json`, which holds date, commit, command, configuration and hardware.

**Proof.** `tests/unit/test_verification.py` and `tests/unit/test_evidence.py`.
