# T16: the cause of every difference

Checked on 17 December 2026 against the text of the PDF pages. The figures are in [comparison.md](comparison.md).

**After both parsers: no difference.** All 1,160 figures have the label, year, value and sign that the companies tagged.

**The first parser alone: 1 wrong, 14 missing, and 6 under a label that no tag has.** All of them are extraction errors, with three causes. No tagging error was found.

| Report, page | What is printed | What Docling made of it | Differences |
|---|---|---|---|
| MOL 2024, p. 52 | "Profit/(Loss) for the year from discontinued operations" (40,893) (449), then "Profit/(Loss) for the year" 355,810 567,455 | the 2024 figure moved one row down, and pushed the next row away from its label | 1 wrong, 2 missing, 2 without a label |
| MOL 2025, p. 201 | "Profit/(Loss) before tax from continuing operation" 482,821 542,303, then the same for "discontinued operation" - (40,893) | the end of the second label joined to the first one. The figures are right | 4 missing, 4 under a label that does not exist |
| MVM 2024 and 2025, p. 9 | "Liabilities" and "Total equity and liabilities", the last two rows | both rows merged into one | 8 missing |

The checks of the statements had found all three without the XBRL data, and the second parser repaired them.

## What is not an error

- **Another period:** "Cash and cash equivalents at the beginning of the year" stands in the column of 2025 and is tagged for the end of 2024. This is right. The comparison uses the year of the column.
- **Another sign:** 138 of the 1,098 figures other than zero are printed with the opposite sign of their tag, such as dividends paid. This is right too, because the tag says that it is a payment. The comparison uses the printed sign, and the value of the tag.

## What the result does not say

- The program was built with these four reports. On a fifth one, read for the first time, 97.9% were right, and the checks refused the rest: [an unseen report](unseen.md).
- The tagged file is another document than the PDF, but both come from the same company. An error the company printed in both is not visible here.
