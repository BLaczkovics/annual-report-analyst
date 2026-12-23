93 commits announce a failing test. In 93 of them tests failed that pass in a later commit.

| Commit | What the test asks for | Failed | Pass from | Note |
|---|---|---|---|---|
| `2a7ccdd` | T05: failing test, options after the case name are taken as the command (PR-2) | 2 | `e376f45` |  |
| `f73f5c2` | T05: failing test, stored proof contains local folder names (PR-2) | 1 | `3096576` |  |
| `1a1ecfd` | T15: failing test: the ingestion image needs fonts | 1 | `078ae36` |  |
| `61a2944` | T15: failing test: a new company needs no new code in the app (ING-11) | 1 | `b1d9551` |  |
| `03e28ea` | T15: failing test: a run without changes leaves the file alone | 1 | `96c59d9` |  |
| `017374c` | Failing test: a status in another form must not be ignored | 3 | `2796132` |  |
| `0558be1` | Failing tests: labels in doubt on a tie, right figures marked failed, GPU lost by the next command | 5 | `ff6f242` |  |
| `baf36aa` | Failing tests: invented plans for input that is no question, and all years instead of the latest (T18) | 4 | `28bf007` |  |
| `80bfa98` | Failing tests: another year or company than asked for, and refusals of questions the reports can answer (T18) | 27 | `c846360` |  |
| `f5806bb` | Failing tests: figures under another name, lost or failed figures in answers, years that cannot be compared (T19) | 57 | `5b78c61` |  |
| `2592302` | Failing test: another company the model does not mention, and recordings for the longer list of lines (T19) | 1 | `5b78c61` | 1 of them whole files that need new code |
| `1f57835` | Failing tests: changes of ratios, lost and mislabelled figures, four more measures (T19) | 76 | `945c595` | 8 renamed or removed since |
| `0a029e5` | Failing test: EBIT in the question, but not in the words the model quotes (T19) | 9 | `945c595` |  |
| `bbd68c9` | Failing test: a figure whose change has no year before is lost beside a ratio (T19) | 1 | `d35bd3b` | 1 renamed or removed since |
| `962ecfc` | Failing test: the same beside the change of a ratio (T19) | 1 | `d35bd3b` |  |
| `b7b5d39` | Failing test: an older report is used without a word (T19) | 2 | `e6af349` |  |
| `ca3ad1f` | Failing tests: an input is offered to the model as the ratio it belongs to (T19) | 2 | `20f1f5d` |  |
| `f0d7628` | Failing tests: a figure given for another year (T19) | 3 | `0d927b8` |  |
| `502c120` | Failing tests: a page named for topics it does not answer, and a search that fails takes the figures with it (T20) | 10 | `d074dbf` |  |
| `9f11ef4` | Failing tests: a page about the figure taken as the answer to the rest, and a damaged reranker that blocks the page (T20) | 22 | `c10d204` |  |
| `f811d35` | Failing tests for the answers: code says what is true of the figures, passages are quoted (T21) | 3 | `c82a229` | 3 of them whole files that need new code |
| `b96593e` | Failing tests for the answers: yes or no by code, only real premises corrected, no quote lost (T21) | 1 | `e3e1211` | 1 of them whole files that need new code |
| `b001246` | Failing tests for the answers: a word only for questions that code understands completely (T21) | 82 | `2e4b187` |  |
| `ae3347a` | Failing tests for the answers: costs, two years, longer questions, rows and beginnings of sentences (T21) | 40 | `188d749` |  |
| `d4ab792` | Failing tests for the verifier: 13 kinds of errors, and right sentences that must pass (T22) | 3 | `19572a8` | 3 of them whole files that need new code |
| `637a04a` | Failing tests: what the held-out sentences showed (T22) | 29 | `12fce4c` | 1 renamed or removed since |
| `9bfac8a` | Failing tests: what the review of the verifier found (T22) | 52 | `7ef3bcd` | 15 renamed or removed since |
| `f312d28` | Failing tests: what the last review of the verifier found (T22) | 34 | `d4d68c4` |  |
| `5c3787c` | Failing test: "indicators" in a quote allowed an added meaning (T22) | 1 | `a983d39` |  |
| `b7f4c81` | Failing test: an answer said the same thing twice (T22) | 1 | `91739ea` | 1 of them whole files that need new code |
| `e6ea3e2` | Failing tests: first page, live steps, passages, pictures, links, spreadsheet and table of figures (T23) | 5 | `b45702f` | 5 of them whole files that need new code |
| `1831db1` | Failing tests: faults of the interface found by the review (T23) | 1 | `b45702f` | 1 of them whole files that need new code |
| `e814817` | Failing tests: faults found by the review of the fixes (T23) | 6 | `ed1be37` |  |
| `778d7a5` | Failing tests: heading without a year, signs in a topic, similar report names, bars in labels (T23) | 5 | `41d15b5` |  |
| `4f13818` | Failing test: every command of the user guide can be run by a stranger; two improvements (T24) | 1 | `021d194` |  |
| `646e7e5` | Failing test: the list of steps stays open while the agent works | 1 | `4a0d97a` |  |
| `e42f2a0` | Failing test: every program that can be started is in the user guide | 2 | `021d194` |  |
| `ee5a6ea` | Failing tests: settings and recorded answers reach the containers, tools say what is missing (T24) | 11 | `fdd6ee9` |  |
| `8b9b8a4` | Failing test: the app does not ask the internet for its own address | 7 | `fdd6ee9` |  |
| `f09f6a8` | Failing tests: gaps in the check of the guide, a copied entry in the manifest (T24) | 6 | `254c414` |  |
| `ecb5f65` | Failing test: a change with the wrong sign counts as right (T25) | 1 | `d99a38b` |  |
| `482771d` | Failing tests: forms of amounts and pages, and answers that are right to say no (T25) | 16 | `f77210a` | 1 renamed or removed since |
| `7c57de1` | Failing tests: calculations with any lines, known lines before the text, years in words (T26) | 24 | `7a2d84b` |  |
| `6d4f85c` | Failing tests: the first search also uses the words of a report (T26) | 3 | `d919c9b` |  |
| `a88df9e` | Failing tests: useful quotes are shown, no header-only passages for the plain RAG (T26) | 9 | `5476898` | 1 renamed or removed since |
| `9d8ceef` | Failing test: the name of a ratio is that ratio (T26) | 9 | `2dcd608` |  |
| `e9b83f6` | Failing test: the line in the words of the question is taken (T26) | 2 | `747eeca` |  |
| `618567f` | Failing tests: comparisons and averages are no calculation (T26) | 5 | `fdb0e7a` |  |
| `c1fde41` | Failing tests: wrong lines, signs and years that a review found (T26) | 53 | `9befe7f` |  |
| `fcbafd8` | Failing test: the name of quite another line is not taken (T26) | 1 | `11a7575` |  |
| `bf73b35` | Failing tests: no sum for a share or a difference (T26) | 5 | `7ac397d` |  |
| `df5e4d9` | Failing test: two years are two sums (T26) | 1 | `c653eb0` |  |
| `5718ebc` | Failing test: the model gets the lines in the same order each time (T26) | 1 | `4912aaa` |  |
| `6a541f4` | Failing tests: open questions and parts of the text are still searched (T26) | 2 | `c71ee0e` |  |
| `3c1d9c9` | Failing test: a company without a report is no part to search for (T26) | 1 | `bf5aebf` |  |
| `88f0a44` | Failing tests: replay mode offers the recorded questions, answers them without a model, refuses others clearly, starts with one command (T27) | 2 | `caf300d` | 2 of them whole files that need new code |
| `4fa1e75` | Failing tests: the fresh start stops a service of a profile, and prints the answer, not a step (T27) | 1 | `1b0a3b2` | 1 of them whole files that need new code |
| `26325af` | Failing test: the fresh start builds with an empty builder (T27) | 1 | `1b0a3b2` | 1 of them whole files that need new code |
| `d39c3f5` | Failing tests: the guide check knows the profiles of Compose (T27) | 3 | `7a761aa` |  |
| `c5594fd` | Failing tests: load test, and waiting is no work of the model (T28) | 1 | `8cb4eae` | 1 of them whole files that need new code |
| `5bad621` | Failing tests: samples of the card are in UTC, the same queries side by side (T28) | 2 | `71da4d0` |  |
| `33702c4` | Failing tests: two requests at once on the graphics card, before and after (T29) | 1 | `8bb8346` | 1 of them whole files that need new code |
| `9da685e` | Failing test: the run with two slots has points by hand (T29) | 1 | `3a04f43` |  |
| `64f886a` | Failing tests: the README, its commands and its numbers (T30) | 1 | `56c0282` | 1 of them whole files that need new code |
| `73c7470` | Failing test: sizes and times without a graphics card (T30) | 1 | `56c0282` | 1 of them whole files that need new code |
| `b30c6cb` | Failing tests: causes, kinds of questions and right answers in the README (T30) | 4 | `56c0282` |  |
| `dd774b8` | Failing tests: answers from the statements alone, times without a graphics card (T30) | 2 | `865660f` |  |
| `02022f5` | Failing tests: no question before the models are there, recorded questions within reach (T31) | 3 | `9344753` |  |
| `1ec1999` | Failing tests: a fresh clone for the processor and the graphics card (T31) | 1 | `64b9470` | 1 of them whole files that need new code |
| `c1148f5` | Failing tests: first start with a lost connection, strict file modes, short model names (T31) | 6 | `af91a37` |  |
| `62cac6f` | Failing test: how long a first start takes (T31) | 1 | `9eb0caf` |  |
| `d3d9fe0` | Failing test: a licence that leaves the reports out | 1 | `7985b68` |  |
| `c179d50` | Failing tests: 2024-25 read as one year, a changed sign, missing names, December, drawing the graph (T32) | 9 | `ee50b47` |  |
| `595b293` | Failing tests: proof of older code is found, and kept only with a reason (T32) | 1 | `497e8ae` | 1 of them whole files that need new code |
| `e7a64c5` | Failing tests: a crash that a command hides is stored as a success (T32) | 1 | `b1284cf` | 1 of them whole files that need new code |
| `bee00bb` | Failing tests: the spreadsheet can be seen on the page | 1 | `8f31ec3` | 1 of them whole files that need new code |
| `5d9a7e1` | Failing tests: a change of the page concerns only the proofs of the page | 3 | `c98ba8e` |  |
| `72ce17b` | Failing tests: a part of a year, dates, averages, other currencies and rounded changes | 42 | `c0fac4b` |  |
| `ec7d476` | Failing test: a refusal says why a part of a year has no figure | 19 | `a73a8bf` |  |
| `512aa37` | Failing tests: recorded questions that show what the app decides | 1 | `e163c56` | 1 of them whole files that need new code |
| `73e6e44` | Failing tests: a recorded question is found however it is typed | 1 | `69af8d9` | 1 of them whole files that need new code |
| `d91c67b` | Failing tests: more ways to write a part of a year, and whole years that were taken for one | 33 | `36c6737` | 1 renamed or removed since |
| `73fd96e` | Failing tests: seasons, the year before the month, years that end in December | 9 | `36c6737` | 2 renamed or removed since |
| `7295192` | Failing tests: a table of an answer is a table in the file | 3 | `31b52e3` |  |
| `641192f` | Failing tests: one spreadsheet with all companies side by side | 1 | `25b38d1` | 1 of them whole files that need new code |
| `adfcad2` | Failing tests: the page begins at its title and then at the last question | 2 | `492a39b` |  |
| `fad493e` | Failing tests: a picture of a page is drawn once for the same figures | 2 | `489f6eb` |  |
| `b219ea8` | Failing tests: the page says that the model failed while it wrote the answer | 6 | `1862973` |  |
| `4bc063f` | Failing tests: the way of a question through the agent is drawn | 38 | `f97a1a5` |  |
| `cd2a11a` | Failing tests: averages over the wrong years, signs and names, months beside an event, remarks on ratios | 31 | `562b956` |  |
| `6068a00` | Failing test: the summer months of a year | 1 | `64d93e5` |  |
| `c0e8d6b` | Failing tests: averages over years in other words, balances beside a flow, events that are an amount | 25 | `b8c851e` |  |
| `4128d1e` | Failing test: the average behind its line | 2 | `f04784c` |  |
