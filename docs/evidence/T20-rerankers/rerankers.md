**Searches the prompts were chosen with**, those with an answer in the reports (22)

| Reranker | A passage that answers is kept | Passages kept that answer | The first one answers | One of the first three answers | Time per search, median | Longest |
|---|---|---|---|---|--:|--:|
| none, order of the search | 20 of 22 (91%) | 59 of 176 (34%) | 11 of 22 (50%) | 18 of 22 (82%) | 0.00 s | 0.00 s |
| ms-marco-minilm-l6 | 20 of 22 (91%) | 59 of 176 (34%) | 16 of 22 (73%) | 18 of 22 (82%) | 0.99 s | 2.52 s |
| ms-marco-minilm-l12 | 20 of 22 (91%) | 65 of 176 (37%) | 15 of 22 (68%) | 18 of 22 (82%) | 1.91 s | 4.68 s |
| bge-reranker-v2-m3 | 21 of 22 (95%) | 75 of 176 (43%) | 14 of 22 (64%) | 18 of 22 (82%) | 11.29 s | 27.74 s |

**Unseen searches**, those with an answer in the reports (10)

| Reranker | A passage that answers is kept | Passages kept that answer | The first one answers | One of the first three answers | Time per search, median | Longest |
|---|---|---|---|---|--:|--:|
| none, order of the search | 9 of 10 (90%) | 26 of 80 (32%) | 7 of 10 (70%) | 8 of 10 (80%) | 0.00 s | 0.00 s |
| ms-marco-minilm-l6 | 10 of 10 (100%) | 27 of 80 (34%) | 6 of 10 (60%) | 7 of 10 (70%) | 1.09 s | 5.49 s |
| ms-marco-minilm-l12 | 9 of 10 (90%) | 26 of 80 (32%) | 6 of 10 (60%) | 7 of 10 (70%) | 1.88 s | 5.08 s |
| bge-reranker-v2-m3 | 10 of 10 (100%) | 28 of 80 (35%) | 8 of 10 (80%) | 10 of 10 (100%) | 10.73 s | 25.74 s |

