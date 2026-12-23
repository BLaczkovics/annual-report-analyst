# User guide

What you can do, how, what you should see, and where the proof is.

**Use the app:** [start it](#start-it) · [ask for a figure](#ask-for-a-figure) · [ratios, changes and calculations](#ask-for-a-ratio-a-change-or-a-calculation) · [search the text](#search-the-text-of-the-reports) · [follow the agent](#follow-what-the-agent-did) · [check a source](#check-a-source) · [spreadsheet](#take-an-answer-into-a-spreadsheet) · [all figures in one spreadsheet](#take-all-figures-into-a-spreadsheet)

**Add data:** [build the data, or add a report](#build-the-data-or-add-a-report) · [read the statements only](#read-the-statements-of-the-reports)

**Test it:** [the code](#check-the-code) · [the figures](#compare-the-figures-with-the-official-data) · [the calculations](#check-the-calculations) · [the 20 questions](#read-the-20-test-questions) · [the answers](#test-the-answers) · [plans](#compare-plans) · [the search](#test-the-search) · [the search module](#test-the-search-module) · [the verifier](#test-the-verifier) · [models](#compare-models) · [what is proven](#see-what-is-proven)

**Change it:** [see the steps in the command line](#see-the-steps-of-an-answer-without-the-page) · [set the model](#set-the-model)

Commands run in the folder of the repository.

| A command begins with | It needs |
|---|---|
| `docker` | only Docker. The first one with `run` builds an image of 2.4 GB. After a change of the code, add `--build` behind `run`. Where the guide says *uses the model*, `docker compose up` has to be running in another window |
| `uv` or `make` | [uv](https://docs.astral.sh/uv/getting-started/installation/), for the second also the program make, and no model. `make reranker` also needs Docker |

On Windows, use WSL for the commands of `uv`, `make` and settings: PowerShell does not know a setting in front of a command, such as `LLM_MODE=replay`. Commands of Docker Compose without a setting in front, such as `docker compose up replay`, also work in PowerShell. On Linux, the containers write as user 1000. If `id -u` gives another number, give everyone write access to `data/` and `evaluation/tagged/` before you build data.

## Start it

**What it does.** One command starts the app and Ollama in containers. The first start also downloads the models, 6.4 GB. They stay in a Docker volume.

**How to operate it.** You need Docker with Compose. Choose one:

| You have | Command |
|---|---|
| any machine | `docker compose up` |
| an NVIDIA GPU with 12 GB | `cp docker/gpu.env .env` once, then `docker compose up`. All other commands in this guide then use the GPU too. Linux needs the [NVIDIA Container Toolkit](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/install-guide.html) for it. If the start fails, delete `.env` to go back to the CPU |
| Ollama on this machine already, with the models `qwen3:8b` and `bge-m3` | `OLLAMA_BASE_URL=http://host.docker.internal:11434 docker compose up --no-deps app`. Put the same setting before every other command that uses the model. To build data, also write `--no-deps` behind `run`, or Compose starts its own Ollama and downloads the models |
| no GPU and no wish to download models | `docker compose up replay`, then open <http://localhost:8502>. It answers from recordings, with no model: the five examples, six questions chosen because the app has to decide something there, such as to search again or to refuse, and all 20 questions of the evaluation, with good and bad answers. All are on the page to click. If you type one, capital letters, spaces and the mark at the end do not matter, but every word does. Every answer says *Recorded answer*. Any other question is refused, with a note that it needs a model |

Then open <http://localhost:8501>, or 8502 in replay mode. If the port is taken, put `APP_PORT=8503`, or `REPLAY_PORT=8503` for replay, before the command. `docker compose down` stops everything and keeps the models. Replay mode is left out by that command: stop it with Ctrl+C, or with `docker compose --profile replay down`.

On Linux, Ollama on the host has to accept connections from containers: start it with `OLLAMA_HOST=0.0.0.0`, and mind that other machines in the network can then reach it too.

**What you should see.** The page opens at once. While models are missing it names them, and nothing can be asked. Then it loads them and says whether they run on the GPU. On a GPU the very first start needs about a minute and a half for this, later ones a few seconds. Without a GPU it works, but a long answer takes much longer.

**Proof.** [All ways to start, with times](evidence/T07/start.txt).

## Ask for a figure

**What it does.** Looks up 32 lines of the balance sheets, income statements and cash flow statements of MOL and MVM for 2023 to 2025. Only earnings per share is missing for MVM, which does not publish it. It can compare companies and years.

**How to operate it.** Click one of the five examples on the empty page, or type a question, such as *What were MOL's total assets in 2025?* The empty page also lists the companies and years, and what the app cannot answer.

![The page before the first question](evidence/AC-01/start.png)

**What you should see.** First the steps, then the answer. Your question stays at the top of the window until you scroll. The answer begins with what answers the question, such as *No. MVM's equity was higher than its total debt in 2025.* Every figure follows with the name of the line as printed, currency, report and page. More than four figures come as a table with a column for each year, changes in a second one, and the sources below.

| If you | the app |
|---|---|
| name no year | takes the latest |
| take something for granted that is not so | says it: *That is not so: MOL's operating cash flow rose from 2024 to 2025.* |
| ask for something it has only in a similar form | says that it has no figure for exactly this, and gives the closest |
| ask for an average of an amount | works it out from the figures of the single years, and shows them. Not for ratios, medians and growth rates, for figures that no sum checks, or if the question has several periods: it says so |
| ask for a figure that a company changed in its next report | gives the newer value, and says what was published first |
| name a company or a year it has no figures for | names what is missing, or asks you to name the company |
| ask for a part of a year, such as *9M 2025*, *in March* or *at 30 June 2025* | says that the statements have full years and their last day only, and gives no figure. For *why did it fall in June 2025?* it gives the change of the year, and says that it is not for June |
| write a date, such as *31.12.2024* or *YE24* | takes the year that ends then |
| ask for euros or dollars | says that it does not convert, and gives the amount as printed |
| name no company | gives the figure for both, or asks you to name one |

**Proof.** `tests/graph/test_graph.py`, `tests/ui/test_answers.py`, [questions the reports do not cover](evidence/AC-04/refusals.txt), [a figure asked in a real browser](evidence/AC-01/page.png), and [a script that looks where the page stands](evidence/T37/top.py).

## Ask for a ratio, a change or a calculation

**What it does.** Calculates ratios and changes from the figures of the statements, never from the text. The model only says what is asked for. For a change, it names the lines behind it.

**How to operate it.**

| Ask for | For example | You get |
|---|---|---|
| a ratio | *MVM net debt 2025* | the result, its formula, and the pages of all inputs |
| a change | *How did MOL's operating profit change in 2025?* | the change, in percent too, and the five lines with the largest effect. The source below the answer lists all of them |
| a change of a ratio | *Did MOL's net debt go up or down in 2025?* | the same, with the lines behind it where the ratio is an amount |
| a calculation of your own | *What are MOL's inventories plus receivables minus payables?* | the result, and every line with its value and page |
| a longer period | *How did MOL's trade payables change since 2023?* | every year, then from end to end. If the company changed a figure in between, the last one is left out, with the reason |

The ratios it knows: operating margin, net margin, current ratio, quick ratio, debt to equity, liabilities to equity, return on equity, operating cash flow to operating profit, effective tax rate, EBITDA, EBITDA margin, net debt, net debt to EBITDA, EBITDA to interest paid, free cash flow, total debt, equity ratio, working capital, and net finance result. The formulas are in `src/analyst/ratios.py`. Companies define some of them differently, so read the formula in the answer before you compare it with a figure from elsewhere.

**What you should see.** The result with its formula and the pages of its inputs. Sentences below the answer tell you what the figure alone does not:

- what a line has in it that the other company's may not, such as leases in MOL's debt
- that a company changed its figures between two years, so that they are not fully comparable
- which figure is missing or did not pass its checks. Then there is no ratio, because the app never estimates

**A calculation of your own** can add, subtract and divide any lines of the three statements, also of both companies or of two years: *What share of MVM's total assets is goodwill?* The model picks the lines, code calculates. **Check the formula in the answer:** of 20 new questions 13 were right, 5 got no result but the parts or a search, and 2 got a result with wrong lines. Name the lines as the report does, then it works best. If the question does not name one of the lines, the answer says so. A part that is no line of a statement, such as a segment or the number of employees, is searched for in the text and never calculated with.

What the list does not have, such as gross margin or interest cover on EBIT, is searched for in the text and not replaced by something similar.

**Proof.** [Ratios and changes against calculations made by hand](evidence/T19/calculations.md), [42 calculations in the words of a user](evidence/T26-sums/sums.md), `tests/unit/test_tools.py`, and [a ratio asked in a real browser](evidence/AC-02-page/page.png).

## Search the text of the reports

**What it does.** Finds passages in the commentary and the notes, lets a model judge each of them, and says what they state, with a quote and the page. Every sentence is compared with its quote before you see it.

**How to operate it.** Ask for something that is in the text, for example *What legal disputes does MOL report in 2024?* You can ask for a figure and its reason in one question. The text comes from the reports for 2024 and 2025. If you ask about the text for 2023, the app searches one of these and does not say that there is no report for 2023.

**What you should see.** One of these:

- usually up to three sentences with their pages. They are marked, because no sum checks the numbers in them
- the words of the report in quotation marks, if the app could not say for sure what a number is, or if its own sentence was wrong twice
- "These passages answer only a part of this"
- "I found no passage in MOL's reports that answers what you ask", with the closest quotes or pages
- "I found nothing about this"

A number in a quoted row of a table can be without its unit, if the table began on an earlier page.

Read the pages before you rely on them. In a test with 20 new questions, the search found the right page for all 10 that the reports answer. With 14 questions in everyday words it was 12. Where the reports have no answer, it said "nothing found" only 4 times in 10 and otherwise named pages that come close. Asked for the reason of a fall, it can quote reasons for rises in smaller parts of it.

**Proof.** [The comparison of models on labelled searches](evidence/T20/models.md), [an answer with every step type](evidence/AC-03/trace.txt), and `tests/graph/test_writing.py`.

## Follow what the agent did

**What it does.** Shows each step as it begins and ends, with its time, its input and its result. For a search, it shows every passage that was judged.

**How to operate it.** Watch the list while the answer is written. When the answer is there, the list closes. Click *Done in …* to open it again, also for earlier questions. Click *Passages for …* to see the passages. If you send a question while another one is running, the running one stops, and its steps so far stay on the page.

![A question about a change and its reason, step by step](evidence/AC-03-page/answer.gif)

**What you should see.**

| Step | What it did |
|---|---|
| plan | which figures, ratios, changes and searches are needed, or why the question cannot be answered |
| facts | the figures found, or what is missing |
| calculate | the ratio, the change or the sum, or which figure stands in the way |
| research | what was searched for, how many passages answer the question, and their pages. Its own four steps stand above it: rewrite (the words searched for), retrieve (the closest passages), rerank (the best twelve), grade (which of them answer) |
| synthesise | which statements about the figures answer the question, and whether the passages state what you ask |
| verify | whether every quote is in its passage, and whether the quote supports the sentence: number, year, sign, unit, direction, cause. If not, the sentence is written again once. Then the quote itself is shown, or nothing |

Below the steps, a picture shows all ways through the agent. The ones your question took are bold, with a number if it took one more than once. The line under it says the same in words.

If the model fails while it writes, a note above the answer says so, and what is shown instead. Figures and calculations do not need it.

For each passage there are two scores and a verdict. *Answers* is kept, *same subject* and *unrelated* are dropped. Similarity says how close the meaning is, the reranker how well the passage fits the question. Compare the scores only within one search.

**Proof.** [The steps and passages of one question](evidence/T23/page.png), `tests/graph/test_watch.py`, `tests/ui/test_answers.py`, `tests/ui/test_path.py`, and `tests/ui/test_model_fails.py`.

## Check a source

**What it does.** Shows where a figure or a quote stands in the report, and why a figure can be trusted.

**How to operate it.** Open a box below the answer. Click the link to open the publisher's PDF at that page, in a new tab.

**What you should see.** For a figure: the line as printed, its [status](#build-the-data-or-add-a-report), the sums it was checked with, and a picture of the table with the figure marked. For a ratio, this for every input. For a quote: the words of the report and the section they are from. Some PDF viewers ignore the page in the link and open the first one; the number is in the text of the link, or for a quote in the title of the box.

**Proof.** [A ratio with its three pages](evidence/AC-02-page/page.png), `tests/ui/test_answers.py`, and `tests/unit/test_pictures.py`.

## Take an answer into a spreadsheet

**What it does.** Writes an answer into an `.xlsx` file, with ratios and changes as formulas. The page can show the same tables.

**How to operate it.** Click *Download as a spreadsheet* below the answer. To look at it first, open *See the spreadsheet here*.

**What you should see.** A file with up to five sheets. The page shows all of them except the first:

| Sheet | Content |
|---|---|
| Answer | the question and the answer. A table in it is a table here too |
| Figures | every printed figure with company, year, unit, report, page, status and link. If a company changed a figure later, it says which value came first |
| Calculations | ratios and changes as formulas on the figures, so you can follow them, or change a figure and see the effect |
| Lines behind a change | the lines that moved a result, with their effect |
| Quotes | sentences from the text with the words of the report, marked as not checked by sums |

**Proof.** [The file of one answer](evidence/AC-02-page/answer.xlsx), `tests/unit/test_workbook.py` and `tests/unit/test_preview.py`.

## Take all figures into a spreadsheet

**What it does.** Writes all lines the app can look up, and all ratios it can calculate, into one `.xlsx` file: a row for each, and a column for each company and year. No model is involved, so it also works in replay mode and while the models are still being downloaded.

**How to operate it.** Click *Download all figures as a spreadsheet*, below the examples on the empty page or below the last answer. The first click takes about two seconds, because the file is only made then.

**What you should see.** A file with three sheets:

| Sheet | Content |
|---|---|
| Comparison | the balance sheet, the income statement, the cash flow statement and the ratios. Printed figures are blue, and a click opens their page in the PDF. Ratios are formulas on them. Yellow means that the company changed the figure in a later report, grey that there is none. The last column gives the reason, and says what a line has in it that the other company's may not |
| Sources | every figure with the line as printed, report, page, status and link, and what was published first if the company changed it |
| Definitions | the formula of each ratio, how each company draws its lines, and what each status means |

The figures and ratios are the ones the app gives in an answer. Payments are negative, as the reports print them, and the formulas count the amount. If you change a figure, the ratios follow, but a formula does not check whether the result still means something. Another company or year in the data gets its own columns.

**Proof.** `tests/unit/test_comparison.py` compares every figure and ratio with the app, and `tests/ui/test_answers.py`.

## Build the data, or add a report

**What it does.** One command downloads the reports, reads every statement with two parsers, recalculates every total, cuts commentary and notes into passages, gives these their embeddings, writes everything to `data/analyst.duckdb`, and draws the pages with statements as pictures into `data/pages/`. Where the first parser made a mistake, the version with more correct sums is kept. The finished file is in the repository, so this is only needed for a new report. Each figure gets a status:

| Status | Meaning |
|---|---|
| `validated` | at least one sum covers it, and all of them are right |
| `restated` | the same, but two reports give different values for that year. Both figures have this status, and the app uses the newer one |
| `unchecked` | no sum covers it, such as earnings per share |
| `failed` | a sum is wrong, the label may belong to another line, or two statements differ and the parsers do not agree on the figure |

A company sometimes prints two values for the same line in two statements, such as depreciation with and without discontinued operations. If each fits the sums of its own statement and both parsers read it the same way, both stay `validated`, and the report lists the difference.

**How to operate it.** Docker is enough. The image takes 2.4 GB, and Docling downloads 500 MB of its own models on the first run. On a machine with an NVIDIA GPU, `.env` has to be there, as described under [Start it](#start-it). Otherwise this command starts Ollama again on the CPU.

```bash
docker compose run --rm ingest
```

| You want | Do this |
|---|---|
| see that adding a report gives the same as reading all at once | `docker compose run --rm evaluate evaluation.add_report`. It uses the model for the search, takes about 7 minutes and changes nothing |
| add a report | add an entry to `ingest/manifest.yaml`: copy one, and change `id`, `company`, `fiscal_year`, the file name, link, checksum and size of the PDF and of its official data (`esef`), the number of pages, and the pages of statements, commentary and notes, each with its `printed_offset` (PDF page minus printed page). Delete `mirror` if there is one. Then run the command |
| add a company | also write `ingest/companies/<company>.yaml`: how its statements add up, and which line is which item, and what a line has in it that other companies show elsewhere (`remarks`). The app takes companies and years from the data |
| download the reports in a fresh copy of the repository, or read everything again after a change of the program | `docker compose run --rm ingest --all`. Without `--all`, reports that are in the database already are not even downloaded |
| see every sum that was right | add `--rules` |
| use the new data in the app | `docker compose up --build` |

**What you should see.** One line for each report and stage while it runs, then a report: one row for each statement, every sum that is wrong or impossible, every line printed differently in two statements, every figure that changed between two reports, the figures that no sum covers, the tables that had to be read again, and the seconds of each stage. Reports that have not changed are skipped. If a sum would fit with more digits at the end of one figure, that figure is named. Nothing is corrected.

All four reports take about 4 minutes with a GPU for the embeddings, one new report about a minute. Of 1,160 figures, 1,132 pass, 28 are unchecked and none fails. Four tables had to be read again.

**Proof.** `tests/ingest/test_run.py`, `tests/ingest/test_check.py`, `tests/ingest/test_fallback.py`, [the fourth report added to three](evidence/AC-09/adding.md), and [the number of sums in each statement and every second reading](evidence/AC-08/reading.md). [With one parser alone](evidence/T12/checks.md), 8 figures failed and 8 were missing.

## Read the statements of the reports

**What it does.** Reads the pages named in `ingest/manifest.yaml`, and turns every figure into a record with label, year, value, unit, page and position. Nothing is stored yet, the result is printed.

**How to operate it.** The PDFs must be in `data/raw/`. In a fresh copy of the repository, `docker compose run --rm ingest --all` downloads them.

```bash
docker compose run --rm evaluate ingest.parse
```

To see into how many passages the text is cut:

```bash
docker compose run --rm evaluate ingest.chunk
```

To check whether the downloaded files are the ones the manifest names. The four `-esef.zip` files are listed as missing until `docker compose run --rm evaluate evaluation.xbrl` has downloaded them. No other command needs them:

```bash
uv run python -m ingest.manifest data/raw
```

For the first command, add the id of a report, such as `mol-2025`, to read only that one, and `--sample 20` for 20 random figures to compare with the PDF.

**What you should see.** One line for each statement with the number of figures and problems, and each problem with its page. All four reports take about 90 seconds and give 1,152 figures. Four statements have problems: there the table was misread, and the program says so instead of guessing. [Building the data](#build-the-data-or-add-a-report) repairs them.

**Proof.** `tests/ingest/test_parse.py`, and [the output for all four reports](evidence/T11/facts.txt).

## Check the code

**What it does.** Runs lint, type check, all tests and the proof check, with the same locked versions as CI. It needs no GPU, no model and no downloaded reports.

**How to operate it.** With [uv](https://docs.astral.sh/uv/getting-started/installation/) installed:

```bash
make check
```

To look into the image of the app instead, which has to be there already and needs Docker:

```bash
uv run python -m tools.image
```

**What you should see.** No error, and `passed` in the last line of the tests. For the image: who runs it, how large it is, and that the programs for reading PDFs are not in it. Tests that need the downloaded reports are skipped if `data/raw/` is empty.

**Proof.** The CI run on each pull request.

## Compare the figures with the official data

**What it does.** The companies also publish their statements with a machine-readable tag on every figure (XBRL). This compares each figure in the database with the tagged one. Pairs are found by statement, label and year, never by the value, so a figure under the wrong label counts as an error. The app never uses these tags.

**How to operate it.**

```bash
docker compose run --rm evaluate evaluation.extraction
```

Add `--first-reading` to see what the first parser alone would have given; this reads the PDFs again and takes about two minutes. The tagged figures are in `evaluation/tagged/`. For a new report, `docker compose run --rm evaluate evaluation.xbrl` downloads its package and reads it. This works only for a report that is in the manifest.

**What you should see.** A line for each statement and company with the figures found, right, wrong, with the wrong sign or scale, and missing, then every figure that is not right. Of 1,160 figures, all are right. With the first parser alone, 1 is wrong and 14 are missing.

**Proof.** `tests/evaluation/test_extraction.py`, [the comparison](evidence/T16/comparison.md), [the cause of every difference](evidence/T16/causes.md), and [a report the program had never seen](evidence/T16/unseen.md).

## Check the calculations

**What it does.** Compares every ratio, 12 changes of lines and 20 changes of ratios with results worked out by hand from the PDF files. They are in `tests/by_hand/calculations.yaml`, each with its calculation.

**How to operate it.**

```bash
uv run python -m evaluation.calculations
```

**What you should see.** `different: 0` in the first line, then a table with both results.

**Proof.** [The table](evidence/T19/calculations.md).

**In the words of a user.** Whether the model picks the right lines for a calculation of your own is tested with 42 questions in `evaluation/sums.yaml`. Rules were added after the `first` set. The `second` was new to them. In Docker, with the app stopped:

```bash
docker compose run --rm evaluate evaluation.sums second
```

You see how many results are right or wrong, then every question with the expected and the given result.

## Read the 20 test questions

**What it does.** Lists the questions the system is tested with, whether the reports hold the answer, and the figures that are scored, with their PDF pages. Use it to check the expected answers against the reports.

**How to operate it.** In the repository folder:

```bash
uv run python -m evaluation.questions
```

**What you should see.** A table with 20 rows. The rubric for explanations, the traps and the quotes are in `evaluation/questions.yaml`. Where the questions come from is in `evaluation/analyst_questions.md`.

**Proof.** [The list](evidence/T17/questions.md) and `tests/evaluation/test_questions.py`.

## Test the answers

**What it does.** Puts the 20 questions to the app and to a plain RAG system, three times each. The plain one has the same reports, language model and vectors, but no reranker, and only one search with 8 passages and one call of the model. The figures and pages of all answers are scored by code. The explanations were scored by hand against a written rubric, from a sheet that hides which system wrote an answer. The points are in `evaluation/results/points.yaml`, each with its reason and, as a cross-check, the points of a larger language model.

**How to operate it.** To score the stored answers again, which needs no model:

```bash
uv run python -m evaluation.score
```

The last table puts the first evaluation beside the last one. `evaluation.score first` shows the first one alone. Its answers, points and causes are in `evaluation/results/first/`. `evaluation.score two-slots` shows the run after the [load test](load-test.md#quality-after-the-change).

To get new answers, which uses the model, stop the app first with `docker compose stop app`, because an open page loads its own model every five seconds. New answers replace the stored ones, and their explanations have to be scored again.

```bash
docker compose run --rm evaluate evaluation.answers
```

With a name, such as `evaluation.answers two-slots`, they go to a folder of their own in `evaluation/results/` and replace nothing.

To put a question of your own to the plain system:

```bash
docker compose run --rm evaluate evaluation.baseline "What were MOL's total assets in 2025?"
```

To see the lines from which the figures for the timing of a person are drawn, or, without `--lines`, to do the timing or show its result:

```bash
uv run python -m evaluation.timing --lines
```

**What you should see.** While it runs, one line for each answer with its time, about 25 minutes in all on an RTX 3060. The scoring prints both systems side by side: figures, pages, points and times, then each question with its three runs.

**Proof.** `tests/evaluation/test_score.py`, `tests/evaluation/test_baseline.py`, and the stored answers in `evaluation/results/`.

## Test the speed

**What it does.** Puts 200 different questions to the app and measures every step of each answer. Then it asks the first 50 again, two and four at a time, to see what happens when several people ask at once. Waiting for the model is counted apart from work on the answer.

**How to operate it.** Stop the app with `docker compose stop app`, and do nothing else with the graphics card. The numbers are how many ask at once, and how many questions:

```bash
docker compose run --rm evaluate evaluation.load run load 1 200
```

```bash
docker compose run --rm evaluate evaluation.load run load 2 50
```

```bash
docker compose run --rm evaluate evaluation.load run load 4 50
```

To measure the use of an NVIDIA card too, start this in a second terminal first. It ends by itself after an hour:

```bash
docker compose exec ollama timeout 3600 nvidia-smi --query-gpu=timestamp,utilization.gpu,memory.used --format=csv,noheader,nounits -l 1 > evaluation/results/load/gpu.csv
```

For the tables, which need no model:

```bash
uv run python -m evaluation.load report load
```

To put two tests side by side, here before and after the second slot:

```bash
uv run python -m evaluation.load compare load load-two-slots
```

To repeat the first test with one slot, write `OLLAMA_NUM_PARALLEL=1` into `.env` and start Ollama again with `docker compose up`. With less than 12 GB on the card, leave it there.

**What you should see.** One line for each answer with its time and the time that is left, about 40 minutes in all on an RTX 3060. The report has the times for each level, step, call to the model and kind of question. New results replace the stored ones in `evaluation/results/load/`.

**Proof.** [What was measured](load-test.md) and `tests/evaluation/test_load.py`.

## Compare plans

**What it does.** Plans the 20 questions and compares each plan with the expected ones. Nothing is looked up, so it shows only whether the system takes the right steps.

**How to operate it.** Uses the model. `building` instead of `evaluation` takes the questions the planner was built with:

```bash
docker compose run --rm evaluate evaluation.plans evaluation
```

With recorded answers it needs no model: `LLM_MODE=replay uv run python -m evaluation.plans evaluation`.

**What you should see.** How many plans are right, how many miss nothing, how many search more than once, the time in the model, and a table with every plan. It takes about a minute on an RTX 3060.

**Proof.** `tests/evaluation/test_plan_comparison.py`, [the 20 plans at the first run of the planner](evidence/T18/plans.md), and [with the released code](evidence/T19-plans/plans.md).

## Test the search

**What it does.** Runs ten searches whose right pages were written down beforehand. This is a test of the search alone. The next section tests what the app makes of it.

**How to operate it.** Uses the model.

```bash
docker compose run --rm evaluate evaluation.search
```

**What you should see.** A table with the place of the first fitting passage for each question, by meaning alone and with both rankings, and the number of questions with a fitting passage among the first 20. The searches are in `evaluation/search_test.yaml`.

**Proof.** `tests/ingest/test_chunk.py`, `tests/rag/test_search.py`, and [the ten searches](evidence/T14/searches.md).

## Test the search module

**What it does.** Runs labelled searches through the whole module: search, rerank, judge, and a second pass if nothing fits. It compares rerankers, or language models, on the same searches. Some have no answer in the reports, and the right result is to say so. The module can also be asked directly, with a question, a company and the years:

```bash
docker compose run --rm evaluate analyst.rag "Does MOL hold any cryptocurrencies?" MOL 2025
```

**How to operate it.** Uses the model. Stop the app first with `docker compose stop app`; Ollama keeps running. Then:

```bash
docker compose run --rm evaluate evaluation.passages models qwen3:8b
```

To compare rerankers on the same passages, name their folders. One is in the image:

```bash
docker compose run --rm evaluate evaluation.passages rerankers models/ms-marco-minilm-l6
```

Start the app again with `docker compose up`. It has to be stopped because an open page loads its own model again every five seconds, which pushes the model being tested out of the graphics memory. The times would then be far too long.

**What you should see.** A table with one row for each model: how many searches kept a passage that answers, how often it rightly said that there is nothing, how many of the passages kept are right, and the time.

**Proof.** `tests/rag/test_subgraph.py`, `tests/graph/test_research.py`, and [the models](evidence/T20/models.md), [the rerankers](evidence/T20-rerankers/rerankers.md), and [two searches with a second pass](evidence/AC-07/traces.md).

## Test the verifier

**What it does.** Runs the verifier on sentences that were judged by reading: right ones, and wrong ones that the model wrote or that were made up for the test. It counts how many wrong ones are caught, and how many right ones are stopped by mistake.

**How to operate it.** There are four sets: `open`, `held_out`, `second` and `third`.

```bash
uv run python -m evaluation.sentences third
```

**What you should see.** The four counts, a table for each kind of error, with how many of it were caught. The checks were improved after the first run of each set, so only the first runs show how the verifier does on new sentences. In the last one, it caught 44 of 60 wrong sentences, and stopped 20 of 60 right ones. A stopped sentence is replaced by the quote itself.

**Proof.** The first runs, on sentences the verifier had never seen: [one](evidence/T22/held-out-first-run.md), [two](evidence/T22-second/second-first-run.md), [three](evidence/T22-third/third-first-run.md).

## Compare models

**What it does.** Gives every model the same 11 planning and 6 writing tasks three times, and counts the right ones. The tasks and the rule for choosing are in `evaluation/model_test.yaml`.

**How to operate it.** This uses the model. `qwen3:8b` is there once the app has started. Download any other one first, and add its name at the end of the second command. If you use an Ollama of your own, download it there:

```bash
docker compose exec ollama ollama pull qwen3:1.7b
```


```bash
docker compose run --rm evaluate evaluation.models qwen3:8b
```

**What you should see.** One table row for each model, then every answer marked `ok` or `FAIL`, with the reason. It takes about a minute for each model on an RTX 3060.

**Proof.** `tests/unit/test_models.py`, and [the comparison the choice rests on](evidence/T09/models.txt).

## See what is proven

**What it does.** `docs/verification.md` lists every requirement with its task, tests, stored proof and result. A requirement is called *passed* only when every task covering it is done and the proof is there.

**How to operate it.** Open [verification.md](verification.md), pick a row and follow the link to the proof. To write the page again after a change:

```bash
make page
```

To see whether anything is missing or still open, and whether a proof is older than the code, after `make check` or `make page`. A change only to the page or the spreadsheet concerns only the proof made in a browser or by a fresh start. Proof that was not made again is listed with its reason in `docs/evidence/kept.yaml`:

```bash
uv run python -m tools.verification --final
```

To check this guide: whether each section has its parts, and whether every link, file and command in it exists:

```bash
uv run python -m tools.guide
```

To run a command and keep its output as proof, with a name for the folder and the requirement it proves. This is only an example, so delete the new folder `AC-00` afterwards. After real proof, run `make page`:

```bash
uv run python -m tools.evidence AC-00 --req EV-1 -- uv run python -m evaluation.questions
```

To see whether someone new gets an answer, from a fresh clone of a branch: it builds without Docker's cache, starts the app with the command of [Start it](#start-it), and clicks the first example. `replay` takes a few minutes. `cpu` and `gpu` download the models again, 6.4 GB, and need port 8501, so stop your own copy first with `docker compose stop`. The clone, its containers and its models are removed afterwards:

```bash
uv run python -m tools.fresh replay main
uv run python -m tools.fresh cpu main
uv run python -m tools.fresh gpu main
```

**What you should see.** A folder under `docs/evidence/` with the output and a `run.json`, which holds date, commit, command, configuration and hardware. The fresh start prints each command with its output, then what the page says about its models, the question, the time and the answer.

**Proof.** `tests/unit/test_verification.py`, `tests/unit/test_evidence.py`, `tests/unit/test_guide.py`, `tests/unit/test_fresh.py`, the fresh starts in [replay mode](evidence/AC-10-replay/start.md), on the [processor](evidence/AC-10-cpu/start.md) and on the [graphics card](evidence/AC-10-gpu/start.md), and [every command of this guide, run as written](evidence/T24/commands.md).

## See the steps of an answer without the page

**What it does.** Prints what each node does for a question, and the answer.

**How to operate it.** Uses the model. Any number of questions, each in quotes:

```bash
docker compose run --rm evaluate tools.trace "What was OMV's revenue in 2024?" "cash MOL"
```

**What you should see.** One line for each node, then the answer or the reason for a refusal.

**Proof.** [Questions the reports do not cover](evidence/AC-04/refusals.txt).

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
| `EMBEDDING_MODEL` | `bge-m3:latest` | model for the search. The stored passages belong to this one, so another one needs new data, and it has to give 1,024 numbers for each passage |
| `ANALYST_DATABASE` | `data/analyst.duckdb` | the figures and passages |
| `RERANKER_PATH` | `models/ms-marco-minilm-l6` | folder of the reranker |
| `LLM_RECORDINGS` | `tests/recordings` | folder of the stored responses |

**How to operate it.** Set a variable before the command, for example `LLM_SEED=8 docker compose up`. In Docker, the last three are fixed, and `OLLAMA_BASE_URL` is the Ollama of Compose. A model other than the default has to be downloaded first, as under [Compare models](#compare-models).

**What you should see.** In replay mode, a request that was never recorded, or that has changed since, stops with a message that names the prompt. It is never answered from an old recording.

**Record again.** Tests that use the real model replay by default. After a change of prompt, the tests that fail have to be recorded again. This needs an Ollama on this machine with both models, because the one in Docker cannot be reached from outside, and the reranker (`make reranker`, 23 MB). A test that asks the app a whole question always replays. Record its question:

```bash
LLM_MODE=record uv run python -m tools.trace "What were MOL's total assets in 2025?"
```

For any other test, put its name in place of `real_model`:

```bash
LLM_MODE=record uv run pytest -k real_model
```

Then commit the new files in `tests/recordings/`.

**Proof.** `tests/unit/test_llm.py`, and [a run against the real model](evidence/T06/live.txt).
