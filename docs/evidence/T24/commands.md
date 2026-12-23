45 commands, as written in the user guide. Not as expected: 2

| Command | Exit code | Seconds | Last line |
|---|---|---|---|
| `docker compose run --rm ingest` | 0 | 3 | - mvm-2025, balance sheet |
| `docker compose run --rm ingest --all` | 0 | 235 | \| **all** \| \| \| 226.6 \| \| |
| `make page` | 2 | 408 | make: *** [Makefile:14: test] Error 1 |
| `make check` | 2 | 419 | make: *** [Makefile:14: test] Error 1 |
| `uv run python -m tools.verification --final` | 1 | 0 | problem: docs/verification.md is out of date; run `make page` and commit it |
| `docker compose run --rm evaluate ingest.parse` | 0 | 178 | 1152 figures |
| `docker compose run --rm evaluate evaluation.add_report` | 0 | 461 | - vectors: lowest similarity of a pair 1.000000 (1 = same direction) |
| `docker compose run --rm evaluate evaluation.search` | 0 | 3 | By meaning alone: 7 of 10. |
| `docker compose run --rm evaluate analyst.rag "Does MOL hold any cryptocurrencies?" MOL 2025` | 0 | 27 | Result: no evidence. |
| `docker compose run --rm evaluate tools.trace "What was OMV's revenue in 2024?" "cash MOL"` | 0 | 7 | figures in the answer: 1 |
| `docker compose run --rm evaluate evaluation.plans evaluation` | 0 | 56 | \| 16 \| How close is MVM to its financial covenants, and what are the exact levels? \| narrative MVM 2025<br>(and 1 more search) \| right \ |
| `docker compose stop app` | 0 | 1 | Container annual-report-analyst-app-1 Stopped |
| `docker compose run --rm evaluate evaluation.passages models qwen3:8b` | 0 | 722 | \| qwen3:8b \| 12 of 14 (86%) \| none \| 22 of 31 (71%) \| 22 of 23 (96%) \| 0 \| 0 \| 5.1 s \| |
| `docker compose run --rm evaluate evaluation.passages rerankers models/ms-marco-minilm-l6` | 0 | 233 | \| ms-marco-minilm-l6 \| 12 of 14 (86%) \| 23 of 168 (14%) \| 5 of 14 (36%) \| 10 of 14 (71%) \| 2.45 s \| 5.16 s \| |
| `docker compose exec ollama ollama pull qwen3:1.7b` | 0 | 1 | success [K[?25h[?2026l |
| `docker compose run --rm evaluate evaluation.models qwen3:8b` | 0 | 81 | Beta Power's revenue in 2025 was [f1]. Net profit for Beta Power in 2025 was not found. |
| `docker compose run --rm evaluate evaluation.baseline "What were MOL's total assets in 2025?"` | 0 | 6 | MOL's total assets in 2025 were HUF 8,193,438 million (MOL annual report 2025, PDF page 199). |
| `docker compose run --rm evaluate evaluation.sums second` | 0 | 89 | \| 324 \| What share of MVM's finance costs in 2025 were foreign exchange losses? \| nothing \| Unrealised foreign exchange gains (-)/losses |
| `uv run python -m evaluation.questions` | 0 | 0 | \| 16 \| How close is MVM to its financial covenants, and what are the exact levels? \| partly \| adjusted EBITDA to interest expenses must  |
| `uv run python -m evaluation.sentences third` | 0 | 1 | \| year \| 0 \| 0 \| 5 \| 5 \| |
| `uv run python -m evaluation.calculations` | 0 | 13 | \| MVM net_debt_to_ebitda 2024 to 2025 \| change \| 0.31 \| 0.31 \| equal \| |
| `uv run python -m evaluation.score` | 0 | 1 | \| Seconds for an answer, longest \| \| 24.6 \| 38.2 \| 11.0 \| 13.0 \| |
| `uv run python -m evaluation.timing --lines` | 0 | 2 | cash flow statement, 1 of 5: financing_cash_flow, income_tax_paid, interest_paid, investing_cash_flow, operating_cash_flow |
| `uv run python -m evaluation.load report load` | 0 | 2 | At 4 at once, 46 of 50 answers are word for word those of one at a time. |
| `uv run python -m evaluation.load compare load load-two-slots` | 0 | 2 | \| 4 \| outside \| 2 \| 8.2 → 4.2 \| |
| `LLM_MODE=replay uv run python -m evaluation.plans evaluation` | 0 | 2 | \| 16 \| How close is MVM to its financial covenants, and what are the exact levels? \| narrative MVM 2025<br>(and 1 more search) \| right \ |
| `docker compose run --rm evaluate evaluation.extraction` | 0 | 1 | - mvm-2025: Cash and cash equivalents at the beginning of the year, 2024: tagged for 2023 |
| `docker compose run --rm evaluate evaluation.xbrl` | 0 | 115 | mvm-2025: {'balance_sheet': 90, 'comprehensive_income': 70, 'cash_flow': 138} |
| `docker compose run --rm evaluate ingest.chunk` | 0 | 99 | \| mvm-2025 \| notes \| 176 \| 394 \| 933 \| |
| `uv run python -m ingest.manifest data/raw` | 0 | 0 | mvm-2025-esef.zip      ok  3091d6633890 |
| `uv run python -m tools.image` | 0 | 1 | zstandard 0.26.0 |
| `uv run python -m tools.guide` | 0 | 0 | docs/user-guide.md: nothing wrong, 53 commands |
| `make reranker` | 0 | 1 | #7 DONE 0.1s |
| `docker compose stop` | 0 | 1 | Container annual-report-analyst-ollama-1 Stopped |
| `docker compose down` | 0 | 0 | Network annual-report-analyst_default Removed |
| `cp docker/gpu.env .env` | 0 | 0 |  |
| `docker compose up` | 0 | 21 | Container annual-report-analyst-ollama-1 Stopped |
| `docker compose up --build` | 0 | 17 | Container annual-report-analyst-ollama-1 Stopped |
| `LLM_SEED=8 docker compose up` | 0 | 15 | Container annual-report-analyst-ollama-1 Stopped |
| `docker compose up replay` | 0 | 5 | Container annual-report-analyst-replay-1 Stopped |
| `docker compose --profile replay down` | 0 | 0 | Network annual-report-analyst_default Removed |
| `OLLAMA_BASE_URL=http://host.docker.internal:11434 docker compose up --no-deps app` | 0 | 89 | Container annual-report-analyst-app-1 Stopped |
| `LLM_MODE=record uv run python -m tools.trace "What were MOL's total assets in 2025?"` | 0 | 4 | figures in the answer: 1 |
| `LLM_MODE=record uv run pytest -k real_model` | 0 | 16 | ===================== 2 passed, 2337 deselected in 13.74s ====================== |
| `uv run python -m tools.evidence AC-00 --req EV-1 -- uv run python -m evaluation.questions` | 0 | 0 | docs/evidence/AC-00/run.json, exit code 0 |

| Command that was not run here | Why |
|---|---|
| `docker compose run --rm evaluate evaluation.answers` | replaces stored results that points by hand or the documents belong to; its own proof is AC-11 |
| `docker compose run --rm evaluate evaluation.load run load 1 200` | replaces stored results that points by hand or the documents belong to; its own proof is AC-12 |
| `docker compose run --rm evaluate evaluation.load run load 2 50` | replaces stored results that points by hand or the documents belong to; its own proof is AC-12 |
| `docker compose run --rm evaluate evaluation.load run load 4 50` | replaces stored results that points by hand or the documents belong to; its own proof is AC-12 |
| `docker compose exec ollama timeout 3600 nvidia-smi --query-gpu=timestamp,utilization.gpu,memory.used --format=csv,noheader,nounits -l 1 > evaluation/results/load/gpu.csv` | replaces stored results that points by hand or the documents belong to; its own proof is AC-12 |
| `uv run python -m tools.fresh replay main` | needs a clone of main; its own proof is AC-10 |
| `uv run python -m tools.fresh cpu main` | needs a clone of main; its own proof is AC-10 |
| `uv run python -m tools.fresh gpu main` | needs a clone of main; its own proof is AC-10 |

Data and recordings after reading all reports again: 550 files. New: 0. Different: data/analyst.duckdb.

After recording again: 550 files. New: 0. Different: tests/recordings/254ac1ae7f603148.json, tests/recordings/4c4445299cd3b234.json, tests/recordings/53555a048a965355.json, tests/recordings/7c2abdb03a35c46d.json.
