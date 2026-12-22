
Loading weights:   0%|          | 0/770 [00:00<?, ?it/s]
Loading weights:  36%|███▌      | 279/770 [00:00<00:00, 2783.84it/s]
Loading weights:  72%|███████▏  | 558/770 [00:00<00:00, 2328.32it/s]
Loading weights: 100%|██████████| 770/770 [00:00<00:00, 2713.40it/s]
mol-2024: tables, 34.4 s
mol-2024: second reading, 0.5 s
mol-2024: checks, 0.0 s
mol-2024: passages, 13.6 s
mol-2024: vectors, 8.3 s
mol-2025: tables, 19.7 s
mol-2025: second reading, 0.6 s
mol-2025: checks, 0.0 s
mol-2025: passages, 20.1 s
mol-2025: vectors, 9.2 s
mvm-2024: tables, 18.5 s
mvm-2024: second reading, 0.6 s
mvm-2024: checks, 0.0 s
mvm-2024: passages, 15.6 s
mvm-2024: vectors, 10.0 s
mol-2024: unchanged
mol-2025: unchanged
mvm-2024: unchanged

Loading weights:   0%|          | 0/770 [00:00<?, ?it/s]
Loading weights:  46%|████▋     | 358/770 [00:00<00:00, 3578.29it/s]
Loading weights:  93%|█████████▎| 716/770 [00:00<00:00, 3406.85it/s]
Loading weights: 100%|██████████| 770/770 [00:00<00:00, 3616.48it/s]
mvm-2025: tables, 21.1 s
mvm-2025: second reading, 1.7 s
mvm-2025: checks, 0.0 s
mvm-2025: passages, 19.7 s
mvm-2025: vectors, 10.8 s

Loading weights:   0%|          | 0/770 [00:00<?, ?it/s]
Loading weights:  47%|████▋     | 365/770 [00:00<00:00, 3630.92it/s]
Loading weights:  95%|█████████▍| 729/770 [00:00<00:00, 3595.59it/s]
Loading weights: 100%|██████████| 770/770 [00:00<00:00, 3703.59it/s]
mol-2024: tables, 20.9 s
mol-2024: second reading, 0.8 s
mol-2024: checks, 0.0 s
mol-2024: passages, 13.8 s
mol-2024: vectors, 8.9 s
mol-2025: tables, 19.4 s
mol-2025: second reading, 0.7 s
mol-2025: checks, 0.0 s
mol-2025: passages, 21.5 s
mol-2025: vectors, 8.4 s
mvm-2024: tables, 19.6 s
mvm-2024: second reading, 0.6 s
mvm-2024: checks, 0.0 s
mvm-2024: passages, 15.1 s
mvm-2024: vectors, 10.0 s
mvm-2025: tables, 19.5 s
mvm-2025: second reading, 1.7 s
mvm-2025: checks, 0.0 s
mvm-2025: passages, 20.1 s
mvm-2025: vectors, 10.6 s
## The only change between the first and the second run

```diff
--- before
+++ after
@@ -82 +82,26 @@
       - {pages: [13, 178], printed_offset: 4}
+
+  - id: mvm-2025
+    company: MVM
+    fiscal_year: 2025
+    pdf:
+      file: mvm-2025.pdf
+      url: https://bet.hu/newkibdata/129451475/MVM%20Group%202025%20annual%20report.pdf
+      sha256: 5bc769a8f56c7ba1c48f45eac53a1e9f245bc7a53a1c3e15fcafb51e4e602337
+      bytes: 10944366
+      pdf_pages: 597
+    esef:
+      file: mvm-2025-esef.zip
+      url: https://filings.xbrl.org/529900ELI5AQ9F74PF85/2025-12-31/ESEF/HU/0/529900ELI5AQ9F74PF85-2025-12-31.zip
+      sha256: 3091d6633890edeaf49eda8e2b2c6fae5cf91bc675a39438032bbb4b612262b3
+      bytes: 11800246
+    statements:
+      comprehensive_income: {pages: [10, 10], printed_offset: 4}
+      balance_sheet: {pages: [8, 9], printed_offset: 4}
+      cash_flow: {pages: [11, 12], printed_offset: 4}
+    commentary:
+      - {pages: [216, 239], printed_offset: 209}
+      - {pages: [241, 253], printed_offset: 209}
+    notes:
+      # Pages 189 to 209: as in 2024.
+      - {pages: [13, 188], printed_offset: 4}
```

## First run

Read: mol-2024, mol-2025, mvm-2024

## Second run

mol-2024, mol-2025, mvm-2024: unchanged, not read again

| Report | Statement | Figures | validated | unchecked | restated | failed | Sums right | wrong | impossible |
|---|---|---|---|---|---|---|---|---|---|
| mol-2024 | income statement | 64 | 52 | 12 | 0 | 0 | 24 | 0 | 0 |
| mol-2024 | other comprehensive income | 50 | 50 | 0 | 0 | 0 | 32 | 0 | 0 |
| mol-2024 | balance sheet | 80 | 80 | 0 | 0 | 0 | 22 | 0 | 0 |
| mol-2024 | cash flow | 90 | 90 | 0 | 0 | 0 | 26 | 0 | 0 |
| mol-2025 | income statement | 64 | 52 | 12 | 0 | 0 | 24 | 0 | 0 |
| mol-2025 | other comprehensive income | 50 | 50 | 0 | 0 | 0 | 32 | 0 | 0 |
| mol-2025 | balance sheet | 80 | 80 | 0 | 0 | 0 | 22 | 0 | 0 |
| mol-2025 | cash flow | 90 | 90 | 0 | 0 | 0 | 26 | 0 | 0 |
| mvm-2024 | balance sheet | 90 | 81 | 0 | 9 | 0 | 20 | 0 | 0 |
| mvm-2024 | comprehensive income | 70 | 65 | 2 | 3 | 0 | 22 | 0 | 0 |
| mvm-2024 | cash flow | 134 | 130 | 0 | 4 | 0 | 20 | 0 | 0 |
| mvm-2025 | balance sheet | 90 | 81 | 0 | 9 | 0 | 20 | 0 | 0 |
| mvm-2025 | comprehensive income | 70 | 65 | 2 | 3 | 0 | 22 | 0 | 0 |
| mvm-2025 | cash flow | 138 | 134 | 0 | 4 | 0 | 20 | 0 | 0 |
| **all** |  | 1160 | 1100 | 28 | 32 | 0 | 332 | 0 | 0 |

## Wrong, or impossible because a line was not read

none

## Printed differently in two statements

none

## Same year, another value in the next report

| Line | Year | Value | In the next report | Status |
|---|---|---|---|---|
| mvm-2024, Trade receivables and other non-derivative financial assets | 2024 | 873,021 | 880,978 | restated, restated |
| mvm-2024, Other non-financial assets | 2024 | 556,751 | 277,731 | restated, restated |
| mvm-2024, Current assets | 2024 | 2,408,321 | 2,137,258 | restated, restated |
| mvm-2024, Total assets | 2024 | 5,975,709 | 5,704,646 | restated, restated |
| mvm-2024, Current provisions | 2024 | 51,555 | 54,827 | restated, restated |
| mvm-2024, Other current non-financial liabilities | 2024 | 977,994 | 703,659 | restated, restated |
| mvm-2024, Current liabilities | 2024 | 2,100,007 | 1,828,944 | restated, restated |
| mvm-2024, Liabilities | 2024 | 3,806,355 | 3,535,292 | restated, restated |
| mvm-2024, Total equity and liabilities | 2024 | 5,975,709 | 5,704,646 | restated, restated |
| mvm-2024, Material-type expenses | 2024 | 3,838,338 | 3,853,112 | restated, restated |
| mvm-2024, Recognition and release of provisions | 2024 | 21,269 | 17,480 | restated, restated |
| mvm-2024, Other operating expenses | 2024 | 429,128 | 418,143 | restated, restated |
| mvm-2024, Changes in trade receivables and other non-derivative financial assets | 2024 | 449,564 | 477,885 | restated, restated |
| mvm-2024, Changes in other non-financial assets | 2024 | 487,556 | 62,583 | restated, restated |
| mvm-2024, Changes in provisions | 2024 | 22,050 | 25,107 | restated, restated |
| mvm-2024, Changes in other non-financial liabilities | 2024 | -418,350 | -24,755 | restated, restated |

## Figures that no sum covers

- mol-2024: Basic earnings per share attributable to owners of the parent (HUF) cont.op. (2)
- mol-2024: Diluted earnings per share attributable to owners of the parent (HUF) cont.op. (2)
- mol-2024: Basic earnings per share attributable to owners of the parent (HUF) discont.op. (2)
- mol-2024: Diluted earnings per share attributable to owners of the parent (HUF) discont.op. (2)
- mol-2024: Basic earnings per share attributable to owners of the parent (HUF) (2)
- mol-2024: Diluted earnings per share attributable to owners of the parent (HUF) (2)
- mol-2025: Basic earnings per share attributable to owners of the parent (HUF) cont.op. (2)
- mol-2025: Diluted earnings per share attributable to owners of the parent (HUF) cont.op. (2)
- mol-2025: Basic earnings per share attributable to owners of the parent (HUF) discont.op. (2)
- mol-2025: Diluted earnings per share attributable to owners of the parent (HUF) discont.op. (2)
- mol-2025: Basic earnings per share attributable to owners of the parent (HUF) (2)
- mol-2025: Diluted earnings per share attributable to owners of the parent (HUF) (2)
- mvm-2024: -of which recognition and reversal of impairment under IFRS 9 (2)
- mvm-2025: -of which recognition and reversal of impairment under IFRS 9 (2)

## Lines of the company file that were not found

- none

## Tables taken from the second parser

- mol-2024, other comprehensive income
- mol-2025, cash flow
- mvm-2024, balance sheet
- mvm-2025, balance sheet

## In this run: tables with a problem, read again

| Report | Statement | Sums right with Docling | with pdfplumber | Kept |
|---|---|---|---|---|
| mvm-2025 | balance sheet | 56 | 62 | pdfplumber |

## In this run: lines of all other tables where the two parsers disagree

- none

## In this run: seconds

| Report | Stage | Pages | Seconds | per page |
|---|---|---|---|---|
| mvm-2025 | tables | 5 | 21.1 | 4.21 |
| mvm-2025 | second reading | 5 | 1.7 | 0.34 |
| mvm-2025 | checks | 5 | 0.0 | 0.00 |
| mvm-2025 | passages | 213 | 19.7 | 0.09 |
| mvm-2025 | vectors | 213 | 10.8 | 0.05 |
| **all** | | | 53.3 | |

## Compared with one run that reads all reports from scratch

- reports: 4 rows, same: True
- facts: 1160 rows, same: True
- checks: 332 rows, same: True
- chunks: 1790 rows, same: True
- vectors: lowest similarity of a pair 1.000000 (1 = same direction)
