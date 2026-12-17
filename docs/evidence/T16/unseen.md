# T16: a report the program had never seen

Run on 17 December 2026 with MOL's annual report for 2023, after the program was finished for the other four. Only an entry in the report list was written: links, checksums and page numbers. No code and no company file was changed for the first run.

| | Tagged figures | Right | Right value, broken label | Wrong value | Status `failed` |
|---|---|---|---|---|---|
| First run | 284 | 278 (97.9%) | 6 | 0 | 12 |
| After the corrections | 284 | 284 | 0 | 0 | 0 |

**The first run is the fair result.** After the corrections the report is no longer unseen.

All 6 figures with a broken label were among the 12 with status `failed`, so none would have reached an answer. The other 6 were right and refused without need.

## What was wrong, and what was changed

| Fault | Cause | Change |
|---|---|---|
| Labels of earnings per share broken, p. 54 | They run over two lines, and Docling split them. The second parser read them correctly, but no sum covers these lines. Both had the same number of correct sums, and Docling's version was kept | With the same number of sums, the version with fewer labels in doubt is kept |
| Four right figures of 2022 marked `failed` | MOL prints two values in two statements. Depreciation is 475,533 on p. 54 and 458,242 on p. 58: the difference of 17,291 is the discontinued operations on p. 109. The profit of the owners differs by 1 | Both stay valid if each fits the sums of its own statement and both parsers read it alike. The difference is reported |

The four reports of the app were read again with the corrected program. Every figure, status, check and passage is the same as before.

## Limits

MOL's reports for 2023 and 2024 look alike. A new company would be a harder test.

**Repeat it:** `tests/ingest/test_unseen.py` runs the whole ingestion on the saved pages of this report. The report itself is not part of the app.
