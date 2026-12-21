37 commands, as written in the user guide. Not as expected: 0

| Command | Exit code | Seconds | Last line |
|---|---|---|---|
| `docker compose run --rm ingest` | 0 | 3 | - mvm-2025, balance sheet |
| `docker compose run --rm ingest --all` | 0 | 207 | \| **all** \| \| \| 198.4 \| \| |
| `make page` | 0 | 166 | wrote docs/verification.md |
| `make check` | 0 | 186 | uv run --locked python -m tools.verification --check |
| `uv run python -m tools.verification --final` | 1 | 0 | problem: DOC-1: still open |
| `docker compose run --rm evaluate ingest.parse` | 0 | 87 | 1152 figures |
| `docker compose run --rm evaluate evaluation.add_report` | 0 | 395 | - vectors: lowest similarity of a pair 1.000000 (1 = same direction) |
| `docker compose run --rm evaluate evaluation.search` | 0 | 2 | By meaning alone: 7 of 10. |
| `docker compose run --rm evaluate analyst.rag "Does MOL hold any cryptocurrencies?" MOL 2025` | 0 | 15 | Result: no evidence. |
| `docker compose run --rm evaluate tools.trace "What was OMV's revenue in 2024?" "cash MOL"` | 0 | 6 | figures in the answer: 1 |
| `docker compose run --rm evaluate evaluation.plans evaluation` | 0 | 42 | \| 16 \| How close is MVM to its financial covenants, and what are the exact levels? \| narrative MVM 2025<br>(and 1 more search) \| right \ |
| `docker compose stop app` | 0 | 1 | Container annual-report-analyst-app-1 Stopped |
| `docker compose run --rm evaluate evaluation.passages models qwen3:8b` | 0 | 247 | \| qwen3:8b \| 10 of 10 (100%) \| 3 of 10 (30%) \| 26 of 43 (60%) \| 26 of 27 (96%) \| 4 \| 0 \| 3.2 s \| |
| `docker compose run --rm evaluate evaluation.passages rerankers models/ms-marco-minilm-l6` | 0 | 38 | \| ms-marco-minilm-l6 \| 10 of 10 (100%) \| 27 of 80 (34%) \| 6 of 10 (60%) \| 7 of 10 (70%) \| 0.73 s \| 1.87 s \| |
| `docker compose exec ollama ollama pull qwen3:1.7b` | 0 | 2 | success [K[?25h[?2026l |
| `docker compose run --rm evaluate evaluation.models qwen3:8b` | 0 | 71 | Beta Power's revenue in 2025 was [f1]. Net profit for Beta Power in 2025 was not found. |
| `uv run python -m evaluation.questions` | 0 | 0 | \| 16 \| How close is MVM to its financial covenants, and what are the exact levels? \| partly \| adjusted EBITDA to interest expenses must  |
| `uv run python -m evaluation.sentences third` | 0 | 1 | \| year \| 0 \| 0 \| 5 \| 5 \| |
| `uv run python -m evaluation.calculations` | 0 | 13 | \| MVM net_debt_to_ebitda 2024 to 2025 \| change \| 0.31 \| 0.31 \| equal \| |
| `LLM_MODE=replay uv run python -m evaluation.plans evaluation` | 0 | 2 | \| 16 \| How close is MVM to its financial covenants, and what are the exact levels? \| narrative MVM 2025<br>(and 1 more search) \| right \ |
| `docker compose run --rm evaluate evaluation.extraction` | 0 | 1 | - mvm-2025: Cash and cash equivalents at the beginning of the year, 2024: tagged for 2023 |
| `docker compose run --rm evaluate evaluation.xbrl` | 0 | 101 | mvm-2025: {'balance_sheet': 90, 'comprehensive_income': 70, 'cash_flow': 138} |
| `docker compose run --rm evaluate ingest.chunk` | 0 | 88 | \| mvm-2025 \| notes \| 176 \| 394 \| 933 \| |
| `uv run python -m ingest.manifest data/raw` | 0 | 1 | mvm-2025-esef.zip      ok  3091d6633890 |
| `uv run python -m tools.image` | 0 | 2 | zstandard 0.26.0 |
| `uv run python -m tools.guide` | 0 | 0 | docs/user-guide.md: nothing wrong, 37 commands |
| `make reranker` | 0 | 4 | #7 DONE 0.1s |
| `docker compose down` | 0 | 1 | Network annual-report-analyst_default Removed |
| `cp docker/gpu.env .env` | 0 | 0 |  |
| `docker compose up` | 0 | 19 | Container annual-report-analyst-ollama-1 Stopped |
| `docker compose up --build` | 0 | 16 | Container annual-report-analyst-ollama-1 Stopped |
| `LLM_SEED=8 docker compose up` | 0 | 13 | Container annual-report-analyst-ollama-1 Stopped |
| `LLM_MODE=replay docker compose up --no-deps app` | 0 | 4 | Container annual-report-analyst-app-1 Stopped |
| `OLLAMA_BASE_URL=http://host.docker.internal:11434 docker compose up --no-deps app` | 0 | 88 | Container annual-report-analyst-app-1 Stopped |
| `LLM_MODE=record uv run python -m tools.trace "What were MOL's total assets in 2025?"` | 0 | 4 | figures in the answer: 1 |
| `LLM_MODE=record uv run pytest -k real_model` | 0 | 13 | ===================== 2 passed, 1687 deselected in 10.85s ====================== |
| `uv run python -m tools.evidence AC-00 --req EV-1 -- uv run python -m evaluation.questions` | 0 | 0 | docs/evidence/AC-00/run.json, exit code 0 |

Data and recordings after reading all reports again: 229 files. New: 0. Different: data/analyst.duckdb.

After recording again: 229 files. New: 0. Different: tests/recordings/1ceb338ddd158bcf.json, tests/recordings/254ac1ae7f603148.json, tests/recordings/4c4445299cd3b234.json, tests/recordings/53555a048a965355.json.
