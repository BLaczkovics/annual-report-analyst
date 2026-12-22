# Annual Report Analyst

Ask questions about the annual reports of two energy groups, MOL and MVM. Every figure in an answer comes with the page it stands on, and every explanation with a quote that code has checked. It runs on your own computer, with open-source models only.

![A question is asked, the steps run, and the answer comes with its sources](docs/evidence/AC-03-page/answer.gif)

## Röviden magyarul

**Mire való?** Kérdezni lehet a MOL és az MVM 2024-es és 2025-ös éves jelentéséről. A program kikeresi vagy kiszámolja a számokat, és mindegyiknél megadja, a PDF melyik oldalán található. A szöveges magyarázatokat a jelentésből vett, ellenőrzött idézetekre alapozza. Hitelelemzőknek és könyvvizsgálóknak készült, akiknek minden számról meg kell tudniuk mutatni, honnan származik. Minden a saját gépen fut, nyílt forráskódú modellekkel.

**Mennyire jó?**

- A mérlegekből, eredménykimutatásokból és cash flow-kimutatásokból kiolvasott mind az 1160 szám egyezik azzal, amit a cégek a hivatalos, géppel olvasható jelentésükben közöltek.
- 20 nehéz elemzői kérdésnél a 49 szükséges számból 21–24 volt helyes, egy egyszerű RAG-rendszernél 15–16. A magyarázatokra 40-ből 15–17 pontot kapott, az egyszerű RAG 7–10-et.
- Ilyen nehéz kérdésekre ez még nem elég: 20-ból 5 válasz volt teljesen jó, és 5-ben téves állítás is szerepelt. A szövegből vett válaszokat ezért mindig ellenőrizni kell a megadott oldalon.
- Videokártyával egy számot kb. 2, egy magyarázatot kb. 16–20 másodperc alatt ad meg.

**Hogyan indul?** Docker kell hozzá. Kipróbáláshoz elég a `docker compose up replay`: ez modell nélkül, felvett válaszokkal működik a <http://localhost:8502> címen. A teljes program a `docker compose up` paranccsal indul a <http://localhost:8501> címen, és első alkalommal 6,4 GB modellt tölt le. A részletek angolul következnek.

## The problem

A credit analyst gets annual reports as PDF files, the ones used here with 293 to 597 pages, and has to answer questions such as *Did the operating margin improve, and what does management say caused it?* Every figure in the credit note has to be defended, so **a plausible wrong number is worse than no answer**. An auditor who checks whether figures are plausible has the same need. Reports of private companies often exist only as PDF, and sending confidential ones to an outside service can be a problem.

**Why an agent, and not one search and one call of a model?** The question above needs two figures from two statements for each year, a calculation, a search of the text, and a check that the text fits the numbers. Plain RAG does no arithmetic and no checking. Whether the extra work pays off was measured, not assumed: see the [results](#results).

How such people work, which tools exist and what those leave open is in [users and existing tools](docs/users.md). That page is desk research. No analyst has used this app yet.

## Start it

You need Docker with Compose, and nothing else.

```bash
git clone https://github.com/BLaczkovics/annual-report-analyst.git
cd annual-report-analyst
```

| You want to | Command | Then open | Images and models |
|---|---|---|---|
| **have a quick look**, with recorded answers and without a model | `docker compose up replay` | <http://localhost:8502> | 0.9 GB |
| **ask your own questions**, on any machine | `docker compose up` | <http://localhost:8501> | 12.5 GB |
| **the same, much faster**, with an NVIDIA card of 12 GB | `cp docker/gpu.env .env`, then `docker compose up` | <http://localhost:8501> | 12.5 GB |

- **The first start takes a while.** It builds the image of the app (0.9 GB), downloads Ollama (5.1 GB on disk) and two models (6.4 GB). The page opens before the models are there and says what is missing. Later starts take seconds.
- **The first question.** Click one of the five examples on the page, such as *What were MOL's total assets in 2025?*
- **Quick look.** It answers the five examples and the 20 questions of the evaluation, all on the first page. It says that they are recorded, and refuses anything else.
- **Without a graphics card it is slow:** 20 to 47 seconds for a figure or a change, and about 3 minutes for a question with a reason, on an Intel i5-13500. With an RTX 3060 it is 2 to 3 seconds and about 24.
- **To stop it**, press Ctrl+C.

If a port is taken, if Ollama already runs on your machine, or if the graphics card is not found: [all ways to start](docs/user-guide.md#start-it). Everything else a person can do is in the [user guide](docs/user-guide.md).

## How it works

```mermaid
flowchart LR
  Q([Question]) --> plan
  plan -- figure, ratio, change --> facts
  plan -- reason, topic --> research
  plan -- not in the reports --> R([Refusal])
  facts -- to calculate --> calculate
  facts --> research
  facts --> synthesise
  calculate --> research
  calculate --> synthesise
  subgraph research ["research, a graph of its own"]
    direction LR
    rewrite --> retrieve --> rerank --> grade
    grade -- nothing fits, once --> rewrite
  end
  research --> synthesise
  synthesise --> verify
  verify -- a sentence is wrong, once --> synthesise
  verify --> A([Answer])
```

| Step | What it does | Model? |
|---|---|---|
| `plan` | splits the question into steps: which figure, ratio, change or topic, for which company and years. Code corrects what the question says otherwise | yes |
| `facts` | looks figures up in the checked statements | no |
| `calculate` | works out ratios, changes, and calculations the user describes | no |
| `research` | searches the text of the reports: other words for the question, search by meaning and by words, ranking, a verdict on each passage, and a second try if nothing fits | yes |
| `synthesise` | picks which prepared statements answer the question, and quotes passages | yes |
| `verify` | checks every sentence against its quote. A wrong one goes back once, then it is left out | no |

- **The path is chosen for each question.** A single figure takes four steps, a question about a reason can take more than ten. Every condition looks only at the state, so it can be tested without a model.
- **The state keeps every result:** plan, figures with page and checks, passages with scores and verdicts, drafts, rejected sentences. The page shows all of it.
- **The tools:** a lookup in the statements, a calculator with formulas, the search, and a spreadsheet of the answer with working formulas.
- **The search is a module of its own.** It knows nothing of the main graph and [can be used alone](docs/user-guide.md#test-the-search-module).

**The data.** The four PDF files are read once, in a separate step, and the result is in the repository. The statements become figures with page and position, and are added up: a total that does not match its lines sends the table to a second parser. The text of the management reports and the notes becomes passages with vectors. A new report needs an entry in a list, and [no change of the code](docs/user-guide.md#build-the-data-or-add-a-report) as long as its statements are laid out in a similar way.

The full design, with sources, is in [design.md](design.md).

## Design decisions

| Decision | Why | What it costs |
|---|---|---|
| **The model never writes a figure of the statements.** It points to a result, and code writes value, unit and page | a number that is not typed cannot be mistyped | sentences about figures sound uniform |
| **Quotes are checked word for word**, sentences by rules | an invented source is caught, and so are many wrong numbers and causes | right sentences are rejected too, and a second draft takes time |
| **Figures and text are kept apart.** Only figures of the statements count as checked | a sum can prove a statement, but not a sentence | tables in the notes are only quoted |
| **DuckDB for figures and vectors**, in one file | about 1,800 passages need no vector database, and anyone who clones the repository has the same data | not made for thousands of reports |
| **No separate API.** Page, evaluation and load test call the same class | the limit is the model, not the web server | a second client would need one |
| **One language model for all steps** | a second one costs memory on the card, and smaller ones found fewer passages | the short steps are slower than they could be |
| **A small reranker on the processor** | leaves the graphics card to the language model | about 8% of the time |

**The model: `qwen3:8b`** with 4-bit weights in Ollama, and `bge-m3` for the vectors. Three open models of this size were tested on this project's own prompts. `qwen3:8b` and `ministral-3:8b` were equally good, and `qwen3:8b` was slightly faster ([comparison](docs/evidence/T09/models.txt)).

**What this gives up against a large hosted model, and what it gains.** No hosted model was measured here, so the first column is a judgement, except where a number is given.

| Given up | Gained |
|---|---|
| **Quality:** weaker plans and explanations. Many rules in the code exist because the small model makes mistakes | **Cost:** no fee for a question |
| **Context:** 8,192 tokens at a time, so at most 12 passages for each search, not a whole report | **Privacy:** no question and no report leaves the computer |
| **Several people at once:** two requests at a time | **Repeatability:** the model cannot change unnoticed. Its answers are nearly the same each time, not always |
| **Speed:** 53 tokens a second, so 16 to 20 seconds for an explanation | **Independence:** no outside service has to be up, or to keep its prices |

## Results

### Are the figures read correctly?

**Yes: all 1,160 figures** of the statements in the four reports are the ones the companies tagged themselves in their official XBRL filings. The first parser alone got 1,145 right. The sums showed which tables had to be read again, without knowing the right figures ([comparison](docs/evidence/T16/comparison.md)).

### Are the answers good?

**Better than plain RAG, and not yet good enough for hard questions.** The 20 questions are ones a credit analyst might ask, chosen before the system was finished. Plain RAG has the same models and reports, but one search and one call. The numbers are the lowest and highest of six runs on two days:

| | Possible | The app | Plain RAG |
|---|--:|--:|--:|
| Figures right, with a page that proves them | 49 | 21 to 24 | 15 to 16 |
| Points for the explanation, by hand | 40 | 15 to 17 | 7 to 10 |
| Questions fully right in all runs of a day | 20 | 5 | 3 |
| Questions with a false statement about the reports | 20 | 5 | 9 |
| Seconds for an answer, median | | 21 to 22 | 4 |
| Seconds for an answer, longest | | 38 to 41 | 11 to 13 |

- **Figures from the statements are its strength.** Where it has to search the text, it is weak: the most frequent cause of a failure is a table that the search did not find.
- **It makes false statements less often**, but it does make them. The usual kind is a right figure for the wrong thing, such as one part given as the whole. So open the page before you use an answer from the text.
- **Is the agent worth it? For figures, ratios and comparisons, yes. For the text alone, not yet:** there it finds little or nothing more than plain RAG, and takes about five times as long.
- **Calculations nobody prepared it for:** 13 of 20 right, 2 wrong, and for the others it gives the parts or passages ([proof](docs/evidence/T26-sums/sums.md)).
- **Differences of up to three points mean nothing.** Plain RAG moved that much from one day to the next without any change. The rules were also improved after a first evaluation, whose results were 19 figures against 14 and 13 points against 11.

Method, every question, every failure with its cause, and the limits: [evaluation](docs/evaluation.md).

### How fast is it, and what limits it?

200 different questions on an NVIDIA RTX 3060 with 12 GB. At first the model worked on one request at a time, now on two. The table shows the 50 questions that were asked at every level, in seconds:

| People at once | Median before | Median now | p95 now | Longest now |
|--:|--:|--:|--:|--:|
| 1 | 2.6 | 2.6 | 25.4 | 27.0 |
| 2 | 10.4 | 3.5 | 37.9 | 41.1 |
| 4 | 22.3 | 13.1 | 51.8 | 65.7 |

- **The bottleneck is the language model.** It writes for 70% of the time, and others wait until it is free. Of 300 answers before the change and 150 after it, none failed.
- **The change:** a second slot in Ollama. It helps when several people ask at once, and does nothing for one person alone.
- **The next step for one person** is to let the model name a sentence by its number instead of copying the quote. That would save an estimated 2 of 16 seconds for an explanation.

Times for each step and kind of question, and what was tried and rejected: [load test](docs/load-test.md).

## Known limits

- **Two companies, two reports each**, in English. Figures are there for 2023 to 2025. Changes in equity, parent companies and sustainability reports are left out.
- **Figures in the notes are not checked.** They are quoted, and the answer says that no sum checks them.
- **Each question stands alone.** A follow-up such as *and for MVM?* does not work.
- **It searches when it should refuse.** *Write a poem about MOL* takes 15 seconds and ends with "I found nothing".
- **No advice and no forecasts.** It does not know share prices, ratings or anything after the reports.
- **The evaluation is small**, and one person who knows the project scored the explanations.

## Next steps

1. **Find a table by its rows, not only by the words around it**: the most frequent cause of a failed answer is a table that the search did not find.
2. **Check that a figure taken from a passage stands for the same year and thing as in the sentence**: this is the most frequent kind of false statement.
3. **Let the model name the number of a sentence instead of copying it as a quote**: it makes explanations faster, and a quote can no longer be wrong or cut off.

All ideas, with their use and a way to measure them: [improvements](docs/improvements.md).

## In this repository

| | |
|---|---|
| [`src/analyst/`](src/analyst/) | the app: `graph/` the agent, `rag/` the search, `ui/` the page |
| [`ingest/`](ingest/) | from the PDF files to the database |
| [`evaluation/`](evaluation/) | questions, plain RAG, scoring, load test, and all raw results |
| [`tests/`](tests/) | run without a model, from recorded answers: `make check` |
| [`docs/verification.md`](docs/verification.md) | every requirement with its test, its proof and the result |
| [`requirements.md`](requirements.md), [`design.md`](design.md), [`tasks.md`](tasks.md) | what was planned, why, and in which order it was built |

The reports belong to MOL and MVM. The PDF files are not in this repository: [`ingest/manifest.yaml`](ingest/manifest.yaml) links to them.
