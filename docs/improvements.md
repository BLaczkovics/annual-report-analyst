# Improvements

What would make this product better if time were no limit. Nothing here is needed for `v1.0`, and nothing here is a mistake or unfinished work: those are fixed in their own task.

An idea that takes 30 minutes or less, with everything that belongs to it, is not listed here. It is built as part of the project. The rule is at the end of `tasks.md`.

Sorted by value, the most useful first.

| No. | Improvement | What gets better | How we would know | Why it takes longer than 30 minutes |
|---|---|---|---|---|
| 1 | Check that a cited passage supports the sentence that cites it | The verifier checks figures, references and citations, but not meaning. A real passage can still be cited for a cause it does not name | sentences with planted wrong causes: how many are found, and how many right ones are rejected | needs a set of sentences labelled by hand, adds LLM calls to every answer, and both evaluation and load test have to run again |
| 2 | Say "nothing found" more reliably, and for each year | The search keeps passages that only come close: of 10 new questions without an answer, it said so for 3. If one of two years has an answer, the other is not searched a second time | new labelled searches: share of "nothing found" among those without an answer, without losing those with one | the 20 new searches are used up once the prompts are changed because of them, so more have to be written and labelled by someone else |
| 3 | Turn the tables in the notes into checked figures | The notes are searched as text, but no sum checks their figures, so an answer can only quote them | figures from the notes that pass a sum, and their score against XBRL | dozens of table layouts, and their figures have to be checked by hand |
| 4 | Add one's own report in the UI, and see at once which figures passed the checks | The need is greatest for private companies, which publish only a PDF | a report nobody prepared for: share of figures that are read and checked | the app cannot write data today, and the list of line items would have to be proposed instead of written by hand |
| 5 | A third company from another industry | Shows whether "no code changes" holds for a layout nobody has seen | code changes needed, time taken, score against XBRL | a new company file written and checked by hand against the PDF |
| 6 | Evaluation questions from an analyst who did not build the system | Questions written by the builder tend to suit the system | score on the new questions beside the score on ours | depends on another person |
| 7 | Follow-up questions, such as "and for MVM?" | Today each question stands alone and has to be complete | pairs of questions, scored like the 20 | changes the planning prompt, so it needs its own test questions and a new evaluation |
| 8 | Questions and answers in Hungarian | Both companies and many of their readers are Hungarian; only the reports are in English | the 20 questions in Hungarian, same score | the chosen reranker is trained on English, so it needs another one and a second evaluation |
| 9 | Let a person confirm an `unchecked` figure, with name and date | Fewer warnings in answers, and it stays visible who checked what | number of `unchecked` figures before and after | a person has to check every figure. Only 28 of 1,160 are unchecked, nearly all of them earnings per share, so the use is small today |
| 10 | Five years instead of two | Trends instead of one comparison | older reports pass the same checks | at least six more reports to find, download and check by hand |
| 11 | Show what changed in the risk section since last year | Analysts read for changes, and a new or reworded risk is easy to miss in a long text (`docs/users.md`) | planted changes: how many are found, and how many reported ones are none | matching moved and reworded paragraphs needs its own method and test |
| 12 | Talk to a credit analyst and an auditor | The users in `docs/users.md` are assumptions | which statements there turn out wrong | depends on other people |
| 13 | Read the adjusted balances for the beginning of a year from the notes | MVM printed new figures for 1 January 2024 in its report for 2025. With them, its current ratio for 2023 is 1.27 instead of 1.21. Today the app only warns that the years are not fully comparable | MVM's figures for 2023, 2024 and 2025 on the same basis | a new kind of table, with two versions of each column and its own checks |
