# Annual Report Analyst

Ask questions about the annual reports of two energy groups, MOL and MVM. Every figure in an answer comes with the page it stands on, and every explanation with a quote that code has checked. It runs on your own computer, with open-source models only.

![A question is asked, the steps run, and the answer comes with its sources](docs/evidence/AC-03-page/answer.gif)

*In real time, on an RTX 3060. This answer needed a second draft and took 34 seconds; a figure takes about 2.*

## Röviden magyarul

Egy hitelelemző vagy könyvvizsgáló több száz oldalas éves jelentésekből dolgozik, és minden számnál meg kell tudnia mutatni, honnan származik. Ez a program ebben segít. A MOL és az MVM 2024-es és 2025-ös éves jelentéseiről lehet kérdezni, és a program minden felhasznált számnál megadja, hogy a PDF melyik oldalán található. A magyarázatokhoz idézetet is ad, és ellenőrzi, hogy az valóban szerepel a jelentésben. Minden a saját gépen fut, nyílt forráskódú modellekkel, így sem a kérdések, sem a jelentések nem kerülnek külső szolgáltatóhoz. Kérdezni angolul lehet, és a válasz is angol.

**Mennyire megbízható?**

- **A pénzügyi kimutatások számait pontosan olvassa ki.** A négy jelentés kimutatásaiból származó 1160 szám mindegyike megegyezik a cégek hivatalos, géppel olvasható jelentéseiben szereplő értékkel.
- **Nehéz kérdéseknél jobb, mint egy egyszerű RAG** (egy keresés, egy modellhívás), **de még nem elég jó.** 20 elemzői kérdéshez 49 számra volt szükség: ebből a programnál 21-24 lett helyes, az egyszerű RAG-nál 15-16. A magyarázatokra adható 40 pontból a program 15-17 pontot kapott, az egyszerű RAG 7-10 pontot. Ezek hat futás legkisebb és legnagyobb értékei.
- **A szöveges válaszokat mindig ellenőrizni kell a megadott oldalon.** A 20 kérdésből csak 5-re adott teljesen jó választ, és ebből 4 helyesen azt jelezte, hogy a jelentésekben nincs meg a válasz. További 5 kérdésnél téves állítás is volt a válaszban.
- **Válaszidő videokártyával:** egy szám kb. 2 másodperc, egy magyarázat jellemzően 16-20, nehéz kérdésnél akár 40.

**Hogyan próbálható ki?** Git és Docker kell hozzá.

- **Gyors kipróbálás:** `docker compose up replay`, majd <http://localhost:8502>. Modell nélkül működik, és 31 kérdésre ad előre rögzített választ.
- **Saját kérdések:** `docker compose up`, majd <http://localhost:8501>. Nagyjából 12,4 GB helyet foglal, ebből 6,4 GB a két modell, amelyet az első induláskor tölt le. Videokártya nélkül is működik, csak jóval lassabban.
- **12 GB-os NVIDIA-kártyával** az első indítás előtt ezt is le kell futtatni: `cp docker/gpu.env .env`.

A részletes leírás angolul következik.

## The problem

A credit analyst gets annual reports as PDF files, the ones used here with 293 to 597 pages, and has to answer questions such as *Did the operating margin improve, and what does management say caused it?* Every figure in the credit note has to be defended, so **a plausible wrong number is worse than no answer**. An auditor who checks whether figures are plausible has the same need. Reports of private companies often exist only as PDF, and sending confidential ones to an outside service can be a problem. MOL and MVM also publish their figures in a machine-readable form (XBRL). That is why they were chosen: it is an independent answer key for what was read from the PDF. The app itself never uses it.

**Why an agent, and not one search and one call of a model?** The question above needs two figures for each year, a calculation, a search of the text, and a check that the text fits the numbers. One search and one call, called plain RAG here (retrieval-augmented generation), does no arithmetic and no checking. Whether the extra work pays off was measured, not assumed: see the [results](#results).

How such people work, which tools exist and what those leave open is in [users and existing tools](docs/users.md). That page is desk research. No analyst has used this app yet.

## Start it

You need Git, and Docker with Compose (Docker Engine 25 or newer). For an NVIDIA card, Linux also needs the [NVIDIA Container Toolkit](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/install-guide.html).

```bash
git clone https://github.com/BLaczkovics/annual-report-analyst.git
cd annual-report-analyst
```

If Git asks for a password that GitHub does not accept, use *Code → Download ZIP* on the GitHub page instead. Unpack it, and open a terminal in the folder that has `docker-compose.yml` in it.

| You want to | Command | Then open | Images and models |
|---|---|---|---|
| **have a quick look**, with recorded answers and without a model | `docker compose up replay` | <http://localhost:8502> | 0.9 GB |
| **ask your own questions**, on any machine | `docker compose up` | <http://localhost:8501> | 12.4 GB |
| **the same, much faster**, with an NVIDIA card of 12 GB | `cp docker/gpu.env .env`, then `docker compose up` | <http://localhost:8501> | 12.4 GB |

- **The first start takes a while.** It builds the image of the app (0.9 GB), downloads Ollama (5.1 GB on disk) and two models (6.4 GB). Until the app is built and Ollama is there, the browser cannot connect. Then the page opens and says which models are still missing. The examples can be clicked as soon as the models are there. From an empty folder, the quick look answered after 1.4 minutes. The full app answered after 21 minutes on the [processor](docs/evidence/AC-10-cpu/start.md) and after 25 on the [graphics card](docs/evidence/AC-10-gpu/start.md), nearly all of it the download of the models at about 5 MB a second. Ollama was there already; where it is not, its download comes on top. If the connection is lost while the models are downloaded, that goes on by itself; if it is lost before the page opens, run the same command again. Later starts take seconds. After an update of the repository, start once with `docker compose up --build`, because the old image would be used again.
- **The first question.** Click one of the five examples on the page, such as *What were MOL's total assets in 2025?*
- **Quick look.** It answers the five examples, six questions in which the app has to decide something (search again, correct a sentence, refuse), and all 20 questions of the evaluation, with good and bad answers. All are on the page to click, and anything else is refused. Open port 8502, although the terminal shows 8501: that is the port inside the container.
- **Without an NVIDIA card it is slow**, also on a Mac: about 20 to 50 seconds for a figure or a change, and about 3 minutes for a question with a reason, on an Intel i5-13500 ([measured](docs/evidence/T30/first-start.txt)). With an RTX 3060 the first two take 2 to 3 seconds, the last typically 24 ([load test](docs/load-test.md)). The loaded models need about 8 GB of memory, on the card or, without one, in Docker.
- **To stop it**, press Ctrl+C.

If a port is taken, if you want to use the Ollama you already have, or if the graphics card is not found: [all ways to start](docs/user-guide.md#start-it). On Windows, the commands above work in PowerShell. Commands that begin with a setting, such as `APP_PORT=8503`, need WSL. Everything else a person can do is in the [user guide](docs/user-guide.md).

## How it works

```mermaid
flowchart LR
  Q([Question]) --> plan
  plan -- figure, ratio, change --> facts
  plan -- reason, topic --> research
  plan -- not in the reports --> R([Refusal])
  facts -- next lookup --> facts
  facts -- to calculate --> calculate
  calculate -- next result --> calculate
  facts --> research
  facts --> synthesise
  calculate --> research
  calculate --> synthesise
  subgraph research ["research, a graph of its own"]
    direction LR
    rewrite --> retrieve --> rerank --> grade
    grade -- nothing fits, once --> rewrite
  end
  research -- next topic --> research
  research --> synthesise
  synthesise --> verify
  verify -- a sentence is wrong, once --> synthesise
  verify --> A([Answer])
```

| Step | What it does | Model? |
|---|---|---|
| `plan` | splits the question into steps: which figure, ratio, change or topic, for which company and years. Code corrects the plan where the question says something else | yes |
| `facts` | looks figures up in the checked statements | no |
| `calculate` | works out ratios, changes, and calculations the user describes | no |
| `research` | searches the text of the reports: other words for the question, search by meaning and by words, ranking, a verdict on each passage, and a second try if nothing fits | yes |
| `synthesise` | picks which prepared statements answer the question, and quotes passages | yes |
| `verify` | checks every sentence about the text against its quote. A wrong one goes back once. If it fails again, the quote alone is shown, or nothing if the report does not have the quote either | no |

- **A question becomes a list of sub-tasks.** Each one says which others it needs, such as a ratio its two figures. Code takes the first open one whose needs are met, and the list is worked off until none is left.
- **The path is chosen for each question.** A single figure takes four steps, a question about a reason can take more than ten. Every condition looks only at the state, so it can be tested without a model. A step that fails does not stop the others: the answer names what is missing.
- **The state keeps every result:** plan, figures with page and checks, passages with scores and verdicts, rejected sentences. The page shows all of it.
- **The tools:** a lookup in the statements, a calculator with formulas, the search, and a spreadsheet of the answer with working formulas. *Download all figures as a spreadsheet* puts both companies side by side: 32 lines and 19 ratios for three years, each figure with a link to its page. It needs no model.
- **The search is a module of its own.** It knows nothing of the main graph and [can be used alone](docs/user-guide.md#test-the-search-module).

**The data.** The four PDF files are read once, in a separate step, and the result is in the repository. The statements become figures with page and position, and are added up. Two parsers read them: where a total does not match its lines, the reading with more correct sums is kept. The text of the management reports and the notes becomes passages with vectors. A new report needs an entry in a list, and a new company also a file that says how its statements add up. The code [stays as it is](docs/user-guide.md#build-the-data-or-add-a-report) as long as the statements are laid out in a similar way.

**Built with** Python and LangGraph, Streamlit for the page, Docling and pdfplumber for the PDF files, DuckDB for the data, and Ollama for the models. The full design, with sources, is in [design.md](design.md).

## Design decisions

| Decision | Why | What it costs |
|---|---|---|
| **The model never writes a figure of the statements.** It points to a result, and code writes value, unit and page | a number that is not typed cannot be mistyped | sentences about figures sound uniform |
| **Quotes are checked word for word**, sentences by rules | an invented source is caught, and so are many wrong numbers and causes | right sentences are rejected too, and a second draft takes time |
| **Figures and text are kept apart.** Only figures of the statements count as checked | a sum can prove a statement, but not a sentence | tables in the notes are only quoted |
| **LangGraph for the workflow**, not a loop of our own | paths that depend on the state, a graph inside a graph, and a report of every step while it runs are ready-made | one more library with rules of its own |
| **DuckDB for figures and vectors**, in one file | about 1,800 passages need no vector database, and anyone who clones the repository has the same data | not made for thousands of reports |
| **No separate API.** Page, evaluation and load test call the same class | the limit is the model, not the web server | a second client would need one |
| **One language model for all steps** | a second one costs memory on the card, and smaller ones found fewer passages | the short steps are slower than they could be |
| **A small reranker on the processor** | leaves the graphics card to the language model. A large one found an answer in 31 of 32 searches instead of 30, but took 10 seconds instead of 0.9 | about 8% of the time for a small gain: without any reranker it is 29 of 32 |

**The model: `qwen3:8b`** with 4-bit weights in Ollama, and `bge-m3` for the vectors. Both fit on a card with 12 GB together. Three open models of this size were tested on this project's own prompts: `qwen3:8b` and `ministral-3:8b` got 39 of 51 right, `granite4.2:8b` 27. By a rule set before the test, the tie went to the faster one, with 1.2 against 1.3 seconds for a call. So the choice is a narrow one ([comparison](docs/evidence/T09/models.txt)).

**What this gives up against a large hosted model, and what it gains.** No hosted model was measured here, so the first column is a judgement, except where a number is given.

| Given up | Gained |
|---|---|
| **Quality:** weaker plans and explanations. Many rules in the code exist because the small model makes mistakes | **Cost:** no fee for a question |
| **Context:** 8,192 tokens at a time, so at most 12 passages in one call, not a whole report | **Privacy:** no question and no report leaves the computer |
| **Several people at once:** two requests at a time on the graphics card, one without it | **Repeatability:** model, libraries and images are pinned, so nothing changes unnoticed. The words can still differ: a day later, 8 of the 20 questions got another text, because an answer also depends on what the server handled before |
| **Speed:** 53 tokens a second, so typically 16 to 20 seconds for an explanation, and up to about 40 for a hard question | **Independence:** no outside service has to be up, or to keep its prices |

## Results

### Are the figures read correctly?

**Yes: all 1,160 figures** of the statements in the four reports are the ones the companies tagged themselves in their official machine-readable filings. The first parser alone got 1,145 right. The sums showed which tables had to be read again, without knowing the right figures ([comparison](docs/evidence/T16/comparison.md)). The program was built with these four reports. On one it had never seen, 278 of 284 figures were right at the first try. The checks held back the other 6, and 6 right ones too ([unseen report](docs/evidence/T16/unseen.md)).

### Are the answers good?

**Better than plain RAG, and not yet good enough for hard questions.** The 20 questions were written by a language model in the role of a credit analyst, before the app was finished. Plain RAG has the same language model, vectors and reports, but no reranker, and only one search and one call with 8 passages in all. The app judges up to 12 for each company and search. The numbers are the lowest and highest of six runs, three on each of two days:

| | Possible | The app | Plain RAG |
|---|--:|--:|--:|
| Figures right, with a page that proves them | 49 | 21 to 24 | 15 to 16 |
| Points for the explanation, by hand | 40 | 15 to 17 | 7 to 10 |
| Questions fully right in all runs of a day | 20 | 5 | 3 |
| Questions with a false statement about the reports | 20 | 5 | 9 |
| Seconds for an answer, median | | 21 to 22 | 4 |
| Seconds for an answer, longest | | 38 to 41 | 11 to 13 |

- **Fully right is rare.** Four of the app's 5, and all 3 of plain RAG, rightly say that the reports do not have the answer. The app's fifth has figures, but is no fair test, because after an earlier trial the app was given a name for the line it asks for.
- **Is the agent worth it? For what the statements alone can answer, yes:** 10 of 12 figures against 5, in 2 to 5 seconds. **For what has to be searched in the text, not yet:** on the other 16 questions 11 to 14 of 37 against 10 to 11, and it takes about six times as long. These are four and 16 questions, so they show a direction, not a rate.
- **Why answers fail:** in 13 of the 20 questions the model left out, misread or invented something, and in 8 the search missed a passage that was needed, often a table.
- **It makes false statements less often**, but it does make them. Over the two days they touched six questions, and in three of these a right figure stood for the wrong thing, such as one part given as the whole. So open the page before you use an answer from the text.
- **The check of the sentences helps, but is no guarantee.** On three sets of sentences it had not seen, it caught 196 of 251 wrong ones, and also stopped 94 of 274 right ones ([details](design.md#6-main-graph)).
- **Calculations nobody prepared it for:** 13 of 20 right, 2 wrong. For the other 5 it found no result: for 2 it gives only the parts, and for 3 it would search the text ([proof](docs/evidence/T26-sums/sums.md)).
- **These questions are no longer new to the app.** Its rules were changed after a first evaluation, which had 19 figures against 14, 13 points against 11, and false statements in 3 questions against 10. It now has a few more figures and points, but also more false statements, and takes 21 seconds instead of 13.
- **Differences of up to three points or figures mean nothing.** Plain RAG moved that much from one day to the next, although only a setting of the model server had changed.

Method, every question, every failure with its cause, and the limits: [evaluation](docs/evaluation.md).

### How fast is it, and what limits it?

200 different questions on an NVIDIA RTX 3060 with 12 GB. At first the model worked on one request at a time, now on two. The table shows the 50 questions that were asked at every level, in seconds. p95 means that 95% of the answers took no longer:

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
- **Full years only.** For nine months, a quarter or a day in June it gives no figure. For *why did it fall in June 2025?* it gives the change of the year, and says so.
- **Figures in the notes are not checked.** They are quoted, and the answer says that no sum checks them.
- **Each question stands alone.** A follow-up such as *and for MVM?* does not work.
- **It searches when it should refuse.** *Write a poem about MOL* takes 15 seconds and ends with "I found nothing".
- **No advice and no forecasts.** It does not know share prices, ratings or anything after the reports.
- **It is not shown that it saves time.** To find a figure of the statements, one person who knows the app needed 28 seconds with it, and 27 with the PDF alone, but missed one of five there ([test](docs/evaluation.md#checking-time)). What the app adds is the page and the marked line.
- **The evaluation is small**, and one person who knows the project scored the explanations.

## Next steps

1. **Check that a figure taken from a passage stands for the same year and thing as in the sentence**: three of the six questions with a false statement had one of this kind, and a plausible wrong figure is worse than none. A first try with rules stopped 46 instead of 45 of 64 new wrong sentences and was [not adopted](docs/improvements.md#tried-rules-for-number-20).
2. **Find a table by its rows, not only by the words around it**: in 8 of the 20 questions the search missed a passage that was needed, and in about half of these it was a table.
3. **Let the model name the number of a sentence instead of copying it as a quote**: explanations come faster, and a quote can no longer be wrong or cut off.

All ideas, with their use and a way to measure them: [improvements](docs/improvements.md).

## In this repository

| | |
|---|---|
| [`src/analyst/`](src/analyst/) | the app: `graph/` the agent, `rag/` the search, `ui/` the page |
| [`ingest/`](ingest/) | from the PDF files to the database |
| [`evaluation/`](evaluation/) | questions, plain RAG, scoring, load test, and all raw results |
| [`tests/`](tests/) | run without a model, from recorded answers: `make check`, which needs [uv](https://docs.astral.sh/uv/getting-started/installation/) and make |
| [`docs/verification.md`](docs/verification.md) | every requirement with its test, its proof and the result |
| [`requirements.md`](requirements.md), [`design.md`](design.md), [`tasks.md`](tasks.md) | what was planned, why, and in which order it was built |

## License

The code and the documents of this project are under the [MIT license](LICENSE). It does not cover the annual reports, which belong to MOL and MVM. Their PDF files are not in this repository: [`ingest/manifest.yaml`](ingest/manifest.yaml) links to them. Text, figures and pictures of single pages from them are in `data/`, `tests/recordings/`, `tests/ingest/`, `evaluation/` and `docs/evidence/`, so that the app and its tests work without a download. The models are not in this repository either, and have licenses of their own.
