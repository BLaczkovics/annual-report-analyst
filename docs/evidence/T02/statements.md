# T02: the primary statements, compared with the parsing rules

Checked on 17 December 2026 against the files in `ingest/manifest.yaml`. All four PDFs and all four ESEF packages open, and their checksums match. Every page with content has a text layer. All amounts are in HUF million unless noted.

| Report | Statement | PDF pages | Layout | Scale is stated | Year columns | Note column | Surprises |
|---|---|---|---|---|---|---|---|
| MOL 2024 | Income statement | 51 | rules between rows, no cell borders | under each year, "HUF million" | `2024`, `2023` | `Notes`, plain numbers | earnings per share in HUF, not million, with decimals; costs printed as positive numbers |
| MOL 2024 | Other comprehensive income | 52 | same | same | `2024`, `2023` | `Notes` | labels over two lines; one label appears twice with different values |
| MOL 2024 | Balance sheet | 53 | same, with section headings | same | `31 Dec 2024`, `31 Dec 2023` | `Notes` | a note number on a heading without values |
| MOL 2024 | Cash flow | 55 | same | same | `2024`, `2023` | lists such as `15, 18` | working capital total stands above its parts; overdraft lines explain the closing cash |
| MOL 2025 | Income statement | 197 | as 2024 | as 2024 | `2025`, `2024` | as 2024 | as 2024 |
| MOL 2025 | Other comprehensive income | 198 | as 2024 | as 2024 | `2025`, `2024` | as 2024 | labels wrap at other places than in 2024 |
| MOL 2025 | Balance sheet | 199 | as 2024 | as 2024 | `31 Dec 2025`, `31 Dec 2024` | as 2024 | none |
| MOL 2025 | Cash flow | 201 | as 2024 | as 2024 | `2025`, `2024` | as 2024 | as 2024 |
| MVM 2024 | Comprehensive income | 10 | full grid; profit or loss and other comprehensive income in one table | title cell, "(in HUF million)" | `2024`, `2023` | `Note III.`, such as `20.` or `1.,2.,3.` | operating profit is printed as `557,359,`; an "of which" row; totals above their parts |
| MVM 2024 | Balance sheet | 8–9 | full grid, two pages, no section headings | same | `31.12.2024`, `31.12.2023` | same | "Derivative financial assets" appears twice |
| MVM 2024 | Cash flow | 11–12 | full grid, two pages | same | `2024`, `2023` | same, also `4.,14.` | value printed beside the middle of a wrapped label; "Dividends received" appears twice |
| MVM 2025 | Comprehensive income | 10 | as 2024 | as 2024 | `2025`, `2024` | as 2024 | labels marked `*` where FY2024 was adjusted |
| MVM 2025 | Balance sheet | 8–9 | as 2024 | as 2024 | `31.12.2025`, `31.12.2024` | as 2024 | same; nine FY2024 figures differ from the 2024 report |
| MVM 2025 | Cash flow | 11–12 | as 2024 | as 2024 | `2025`, `2024` | as 2024 | same |

## Number formats found

| Format | Example | Where |
|---|---|---|
| thousands separated by commas | `9,178,677` | all |
| negative in parentheses | `(118,501)`, `(55.11)` | MOL |
| negative with a hyphen | `-116,415` | MVM |
| nil as a hyphen, or as `0` | `-`, `0` | hyphen in both, `0` in MVM |
| decimals | `496.19` | MOL, earnings per share |
| stray comma after the number | `557,359,` | MVM 2024, operating profit, printed that way on the page |

No typographic minus sign and no space as thousands separator occur in the statements.

## FY2024 in both reports

- **MOL:** all 140 figures that could be compared are the same.
- **MVM:** 128 are the same and 16 differ. Total assets went from 5,975,709 to 5,704,646. The 2025 report marks the changed lines and gives a presentation change as the reason (Note II.8). Current assets, current liabilities and total liabilities are among them. Operating profit and equity are not.

## Accounting rules tried on the PDF text

Every subtotal of the income statement, balance sheet and cash flow was recalculated, for both year columns of all four reports; for MVM also other comprehensive income. All 228 checks are exact, with no rounding difference.

| Rule | Result |
|---|---|
| MVM: opening cash + net change + exchange differences = closing cash | exact |
| MOL: the same rule | **does not apply**: MOL includes exchange differences in the change and explains the rest with overdraft and held-for-sale lines |
| Closing cash in the cash flow = cash in the balance sheet | true for MOL, **not for MVM** (280,941 against 297,501 for FY2024) |

## Trial run of Docling 2.159.1

CPU only, accurate table mode, no OCR, nine statement pages. Including start-up: 22.7 s for five MVM pages, 13.4 s for three MOL pages, 5.4 s for one.

| Page | Result |
|---|---|
| MVM 2024, p. 8, 10, 11, 12 | right, wrapped labels joined, `557,359,` kept as printed |
| MVM 2024, p. 9 | last two rows merged: `3,806,355 5,975,709` in one cell |
| MOL 2024, p. 51 | scale merged into the first row: `HUF million 9,178,677` |
| MOL 2024, p. 52 | same; `(40,893)` moved down one row and away from its label; wrapped labels split |
| MOL 2024, p. 53 | scale placed in the row "NON-CURRENT ASSETS" |
| MOL 2024, p. 55 | right |

## XBRL packages

| Package | Tagged figures without extra dimensions | Own label entries |
|---|---|---|
| MOL 2024 | 312 | 37 |
| MOL 2025 | 313 | 21 |
| MVM 2024 | 316 | 66 |
| MVM 2025 | 322 | 72 |

The packages carry labels for the companies' own extra tags only, not for the standard IFRS ones. The tagged figures sit in ordinary table rows, so the printed row label is available. In the four statements in scope, every row label of a tagged figure was also found in the text of the PDF pages.
