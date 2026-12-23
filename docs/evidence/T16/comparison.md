 Container annual-report-analyst-evaluate-run-51c10e21f63a Creating 
 Container annual-report-analyst-evaluate-run-51c10e21f63a Created 
## Before: the first parser alone

| Report | Statement | Tagged | Found | Right | of those found | Wrong | Sign | Scale | Missing | Not tagged |
|---|---|---|---|---|---|---|---|---|---|---|
| mol-2024 | income statement | 64 | 100.0% | 64 | 100.0% | 0 | 0 | 0 | 0 | 0 |
| mol-2024 | other comprehensive income | 50 | 96.0% | 47 | 97.9% | 1 | 0 | 0 | 2 | 2 |
| mol-2024 | balance sheet | 80 | 100.0% | 80 | 100.0% | 0 | 0 | 0 | 0 | 0 |
| mol-2024 | cash flow | 90 | 100.0% | 90 | 100.0% | 0 | 0 | 0 | 0 | 0 |
| mol-2025 | income statement | 64 | 100.0% | 64 | 100.0% | 0 | 0 | 0 | 0 | 0 |
| mol-2025 | other comprehensive income | 50 | 100.0% | 50 | 100.0% | 0 | 0 | 0 | 0 | 0 |
| mol-2025 | balance sheet | 80 | 100.0% | 80 | 100.0% | 0 | 0 | 0 | 0 | 0 |
| mol-2025 | cash flow | 90 | 95.6% | 86 | 100.0% | 0 | 0 | 0 | 4 | 4 |
| mvm-2024 | balance sheet | 90 | 95.6% | 86 | 100.0% | 0 | 0 | 0 | 4 | 0 |
| mvm-2024 | comprehensive income | 70 | 100.0% | 70 | 100.0% | 0 | 0 | 0 | 0 | 0 |
| mvm-2024 | cash flow | 134 | 100.0% | 134 | 100.0% | 0 | 0 | 0 | 0 | 0 |
| mvm-2025 | balance sheet | 90 | 95.6% | 86 | 100.0% | 0 | 0 | 0 | 4 | 0 |
| mvm-2025 | comprehensive income | 70 | 100.0% | 70 | 100.0% | 0 | 0 | 0 | 0 | 0 |
| mvm-2025 | cash flow | 138 | 100.0% | 138 | 100.0% | 0 | 0 | 0 | 0 | 0 |
| **MOL** |  | 568 | 98.9% | 561 | 99.8% | 1 | 0 | 0 | 6 | 6 |
| **MVM** |  | 592 | 98.6% | 584 | 100.0% | 0 | 0 | 0 | 8 | 0 |
| **all** |  | 1160 | 98.8% | 1145 | 99.9% | 1 | 0 | 0 | 14 | 6 |

### Every figure that is not right

| Report | Statement | Label | Year | Ours | Tagged | Result | PDF page |
|---|---|---|---|---|---|---|---|
| mol-2024 | other comprehensive income | Profit/(Loss) for the year from discontinued operations | 2024 |  | -40,893,000,000 | missing |  |
| mol-2024 | other comprehensive income | Profit/(Loss) for the year | 2024 | (40,893) | 355,810,000,000 | wrong | 52 |
| mol-2024 | other comprehensive income | Profit/(Loss) for the year | 2023 |  | 567,455,000,000 | missing |  |
| mol-2024 | other comprehensive income |  | 2024 | 355,810 |  | not tagged | 52 |
| mol-2024 | other comprehensive income |  | 2023 | 567,455 |  | not tagged | 52 |
| mol-2025 | cash flow | Profit/(Loss) before tax from continuing operation | 2025 |  | 482,821,000,000 | missing |  |
| mol-2025 | cash flow | Profit/(Loss) before tax from continuing operation | 2024 |  | 542,303,000,000 | missing |  |
| mol-2025 | cash flow | Profit/(Loss) before tax from discontinued operation | 2025 |  | 0 | missing |  |
| mol-2025 | cash flow | Profit/(Loss) before tax from discontinued operation | 2024 |  | -40,893,000,000 | missing |  |
| mol-2025 | cash flow | Profit/(Loss) before tax from continuing operation discontinued operation | 2025 | 482,821 |  | not tagged | 201 |
| mol-2025 | cash flow | Profit/(Loss) before tax from continuing operation discontinued operation | 2024 | 542,303 |  | not tagged | 201 |
| mol-2025 | cash flow | Profit/(Loss) before tax from | 2025 | - |  | not tagged | 201 |
| mol-2025 | cash flow | Profit/(Loss) before tax from | 2024 | (40,893) |  | not tagged | 201 |
| mvm-2024 | balance sheet | Liabilities | 2024 |  | 3,806,355,000,000 | missing |  |
| mvm-2024 | balance sheet | Liabilities | 2023 |  | 5,088,726,000,000 | missing |  |
| mvm-2024 | balance sheet | Total equity and liabilities | 2024 |  | 5,975,709,000,000 | missing |  |
| mvm-2024 | balance sheet | Total equity and liabilities | 2023 |  | 7,025,452,000,000 | missing |  |
| mvm-2025 | balance sheet | Liabilities | 2025 |  | 3,673,036,000,000 | missing |  |
| mvm-2025 | balance sheet | Liabilities | 2024 |  | 3,535,292,000,000 | missing |  |
| mvm-2025 | balance sheet | Total equity and liabilities | 2025 |  | 5,717,106,000,000 | missing |  |
| mvm-2025 | balance sheet | Total equity and liabilities | 2024 |  | 5,704,646,000,000 | missing |  |

## After: the figures in the database

| Report | Statement | Tagged | Found | Right | of those found | Wrong | Sign | Scale | Missing | Not tagged |
|---|---|---|---|---|---|---|---|---|---|---|
| mol-2024 | income statement | 64 | 100.0% | 64 | 100.0% | 0 | 0 | 0 | 0 | 0 |
| mol-2024 | other comprehensive income | 50 | 100.0% | 50 | 100.0% | 0 | 0 | 0 | 0 | 0 |
| mol-2024 | balance sheet | 80 | 100.0% | 80 | 100.0% | 0 | 0 | 0 | 0 | 0 |
| mol-2024 | cash flow | 90 | 100.0% | 90 | 100.0% | 0 | 0 | 0 | 0 | 0 |
| mol-2025 | income statement | 64 | 100.0% | 64 | 100.0% | 0 | 0 | 0 | 0 | 0 |
| mol-2025 | other comprehensive income | 50 | 100.0% | 50 | 100.0% | 0 | 0 | 0 | 0 | 0 |
| mol-2025 | balance sheet | 80 | 100.0% | 80 | 100.0% | 0 | 0 | 0 | 0 | 0 |
| mol-2025 | cash flow | 90 | 100.0% | 90 | 100.0% | 0 | 0 | 0 | 0 | 0 |
| mvm-2024 | balance sheet | 90 | 100.0% | 90 | 100.0% | 0 | 0 | 0 | 0 | 0 |
| mvm-2024 | comprehensive income | 70 | 100.0% | 70 | 100.0% | 0 | 0 | 0 | 0 | 0 |
| mvm-2024 | cash flow | 134 | 100.0% | 134 | 100.0% | 0 | 0 | 0 | 0 | 0 |
| mvm-2025 | balance sheet | 90 | 100.0% | 90 | 100.0% | 0 | 0 | 0 | 0 | 0 |
| mvm-2025 | comprehensive income | 70 | 100.0% | 70 | 100.0% | 0 | 0 | 0 | 0 | 0 |
| mvm-2025 | cash flow | 138 | 100.0% | 138 | 100.0% | 0 | 0 | 0 | 0 | 0 |
| **MOL** |  | 568 | 100.0% | 568 | 100.0% | 0 | 0 | 0 | 0 | 0 |
| **MVM** |  | 592 | 100.0% | 592 | 100.0% | 0 | 0 | 0 | 0 | 0 |
| **all** |  | 1160 | 100.0% | 1160 | 100.0% | 0 | 0 | 0 | 0 | 0 |

### Every figure that is not right

none

## Tagged for another year than the column they stand in

- mol-2024: Cash and cash equivalents at the beginning of the year, 2024: tagged for 2023
- mol-2024: Cash and cash equivalents at the beginning of the year, 2023: tagged for 2022
- mol-2025: Cash and cash equivalents at the beginning of the year, 2025: tagged for 2024
- mol-2025: Cash and cash equivalents at the beginning of the year, 2024: tagged for 2023
- mvm-2024: Cash and cash equivalents at the beginning of the year, 2024: tagged for 2023
- mvm-2024: Cash and cash equivalents at the beginning of the year, 2023: tagged for 2022
- mvm-2025: Cash and cash equivalents at the beginning of the year, 2025: tagged for 2024
- mvm-2025: Cash and cash equivalents at the beginning of the year, 2024: tagged for 2023
