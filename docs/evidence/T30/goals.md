# T30: the README, read against the project goals

Read line by line on 22 December 2026. The numbers are checked by `tests/evaluation/test_readme.py`.

| Goal | Where the README serves it |
|---|---|
| G01 a real problem | *The problem*: who, what they need, why it matters, and that no analyst was asked. *Known limits*: no time saved was shown |
| G02 is an agent worth it | *The problem* asks it, *Are the answers good?* answers it with numbers: yes for the statements, not yet for the text |
| G03 search as a module | *How it works*: a graph of its own, with a link to using it alone |
| G04 one job for each node | *How it works*: diagram and table of the steps |
| G05 chooses its own path | *How it works*: conditions in the diagram, "The path is chosen for each question" |
| G06 independent steps | *How it works*: `plan` splits, and a step that fails does not stop the others |
| G07 every result is kept | *How it works*: "The state keeps every result", and the page shows it |
| G08 tools, not the model | *How it works*: `facts` and `calculate` without a model. First row of *Design decisions* |
| G09 data that can be trusted | *The data*, and *Are the figures read correctly?*, with a report the program had not seen |
| G10 one graphics card, open models | *Start it*, and the choice of the model in *Design decisions* |
| G11 the cost of a local model | the table "What this gives up", and the quick look without a model |
| G12 show what the agent did | the recording at the top |
| G13, G14 containers, one command | *Start it*, with sizes and times as [measured](first-start.txt) |
| G15 how good it is | *Results*, with conclusions, causes and what the numbers cannot show |
| G16 how fast it is | *How fast is it, and what limits it?*: times, bottleneck, one change, one proposal |
| G17 explains itself | all parts of DOC-1, with the Hungarian summary first |
| G18 same results elsewhere | "Repeatability", and the data in the repository. A fresh clone is tested in T31 |
| G19 readable and tested | *In this repository*. The code itself is no matter for a README |

## What the reading changed

Two rounds of checking the text against the results, the code and the goals corrected these claims:

- The most frequent cause of a failure is what the model does with a passage (13 questions), not a passage that was not found (8). `docs/evaluation.md` and `docs/improvements.md` said it wrongly too.
- "Fully right" now says that four of the app's five answers rightly state that the reports do not have it.
- The comparison with plain RAG is split by whether the text had to be searched, not by the kind of question.
- A right figure for the wrong thing is behind three of the six questions with a false statement in two days, not three of five in one.
- What got worse after the first evaluation is named: more false statements, and more time.
- What the check of sentences misses, and the right sentences it stops, are given as numbers.
