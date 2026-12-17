# Improvements

What would make this product better if time were no limit. Nothing here is needed for `v1.0`, and nothing here is a mistake or unfinished work: those are fixed in their own task. How ideas get on this list and off it is described at the end of `tasks.md`.

Sorted by value, the most useful first.

| No. | Improvement | What gets better | Where the idea comes from | How we would know | Size |
|---|---|---|---|---|---|
| 1 | Check that a cited passage supports the sentence that cites it | The verifier checks figures, references and citations, but not meaning. A real passage can still be cited for a cause it does not name | verifier, GR-4 | sentences with planted wrong causes: how many are found, and how many right ones are rejected | large |
| 2 | Calculate which lines moved a result, and compare that with what management says | "Why did operating profit fall?" gets an answer from the figures too, not only from the commentary | the user's question in `requirements.md`, section 1 | compared with a calculation by hand for both companies | medium |
| 3 | Read the notes to the accounts | Many answers to "what is in this line?" stand only there | excluded in `requirements.md`, section 4 | questions refused today get a right answer with a page | large |
| 4 | Add one's own report in the UI, and see at once which figures passed the checks | The need is greatest for private companies, which publish only a PDF | excluded in section 4, although section 1 argues with these companies | a report nobody prepared for: share of figures that are read and checked | large |
| 5 | A third company from another industry | Shows whether "no code changes" holds for a layout nobody has seen | ING-11; all formats so far come from two companies | code changes needed, time taken, score against XBRL | medium |
| 6 | Evaluation questions from an analyst who did not build the system | Questions written by the builder tend to suit the system | EV-5 | score on the new questions beside the score on ours | small, needs a person |
| 7 | Follow-up questions, such as "and for MVM?" | Today each question stands alone and has to be complete | state of the graph holds one question | pairs of questions, scored like the 20 | medium |
| 8 | Questions and answers in Hungarian | Both companies and many of their readers are Hungarian; only the reports are in English | language of the interface | the 20 questions in Hungarian, same score | medium |
| 9 | Let a person confirm an `unchecked` figure, with name and date | Fewer warnings in answers, and it stays visible who checked what | TL-4, figures that no sum covers | number of `unchecked` figures before and after | medium |
| 10 | Export an answer with figures, formula and pages as a spreadsheet | An auditor has to file the evidence, not only read it | the user in section 1 | every cell leads back to a page | medium |
| 11 | Five years instead of two | Trends instead of one comparison | D2 | older reports pass the same checks | large |
| 12 | When a sum fails, name each figure that would make it fit if digits had been cut off at its end, for example "fits if `557,359,` were 557,359,120" | The cause of a failed check is found faster. The figure stays `failed` until a person has looked at the page | stray comma in MVM's 2024 report | planted cut-off figures are named | small |
