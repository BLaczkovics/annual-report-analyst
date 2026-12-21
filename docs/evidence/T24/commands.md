32 commands, as written in the user guide. Not as expected: 0

| Command | Exit code | Seconds | Last line |
|---|---|---|---|
| `docker compose run --rm ingest` | 0 | 3 | - mvm-2025, balance sheet |
| `make page` | 0 | 172 | wrote docs/verification.md |
| `make check` | 0 | 173 | uv run --locked python -m tools.verification --check |
| `uv run python -m tools.verification --final` | 1 | 0 | problem: DOC-1: still open |
| `docker compose run --rm evaluate ingest.parse` | 0 | 87 | 1152 figures |
| `docker compose run --rm evaluate evaluation.add_report` | 0 | 399 | - vectors: lowest similarity of a pair 1.000000 (1 = same direction) |
| `docker compose run --rm evaluate evaluation.search` | 0 | 3 | By meaning alone: 7 of 10. |
| `docker compose run --rm evaluate analyst.rag "Does MOL hold any cryptocurrencies?" MOL 2025` | 0 | 14 | Result: no evidence. |
| `docker compose run --rm evaluate tools.trace "What was OMV's revenue in 2024?" "cash MOL"` | 0 | 8 | figures in the answer: 1 |
| `docker compose run --rm evaluate evaluation.plans evaluation` | 0 | 43 | \| 16 \| How close is MVM to its financial covenants, and what are the exact levels? \| narrative MVM 2025<br>(and 1 more search) \| right \ |
| `docker compose stop app` | 0 | 1 | Container annual-report-analyst-app-1 Stopped |
| `docker compose run --rm evaluate evaluation.passages models qwen3:8b` | 0 | 260 | \| qwen3:8b \| 10 of 10 (100%) \| 3 of 10 (30%) \| 26 of 43 (60%) \| 26 of 27 (96%) \| 4 \| 0 \| 3.2 s \| |
| `docker compose run --rm evaluate evaluation.models qwen3:8b` | 0 | 73 | Beta Power's revenue was [f1] in 2025. Net profit for Beta Power in 2025 was not found. |
| `uv run python -m evaluation.questions` | 0 | 0 | \| 16 \| How close is MVM to its financial covenants, and what are the exact levels? \| partly \| adjusted EBITDA to interest expenses must  |
| `uv run python -m evaluation.sentences third` | 0 | 1 | \| year \| 0 \| 0 \| 5 \| 5 \| |
| `uv run python -m evaluation.calculations` | 0 | 13 | \| MVM net_debt_to_ebitda 2024 to 2025 \| change \| 0.31 \| 0.31 \| equal \| |
| `LLM_MODE=replay uv run python -m evaluation.plans evaluation` | 0 | 3 | \| 16 \| How close is MVM to its financial covenants, and what are the exact levels? \| narrative MVM 2025<br>(and 1 more search) \| right \ |
| `docker compose run --rm evaluate evaluation.extraction` | 0 | 2 | - mvm-2025: Cash and cash equivalents at the beginning of the year, 2024: tagged for 2023 |
| `docker compose run --rm evaluate evaluation.xbrl` | 0 | 127 | mvm-2025: {'balance_sheet': 90, 'comprehensive_income': 70, 'cash_flow': 138} |
| `docker compose run --rm evaluate ingest.chunk` | 0 | 91 | \| mvm-2025 \| notes \| 176 \| 394 \| 933 \| |
| `uv run python -m ingest.manifest data/raw` | 0 | 0 | mvm-2025-esef.zip      ok  3091d6633890 |
| `uv run python -m tools.image` | 0 | 1 | zstandard 0.26.0 |
| `uv run python -m tools.guide` | 0 | 0 | docs/user-guide.md: nothing wrong, 32 commands |
| `make reranker` | 0 | 1 | #7 DONE 0.1s |
| `docker compose down` | 0 | 1 | Network annual-report-analyst_default Removed |
| `cp docker/gpu.env .env` | 0 | 0 |  |
| `docker compose up` | 0 | 17 | Container annual-report-analyst-ollama-1 Stopped |
| `docker compose up --build` | 0 | 14 | Container annual-report-analyst-ollama-1 Stopped |
| `LLM_MODE=replay docker compose up --no-deps app` | 0 | 4 | Container annual-report-analyst-app-1 Stopped |
| `OLLAMA_BASE_URL=http://host.docker.internal:11434 docker compose up --no-deps app` | 0 | 94 | Container annual-report-analyst-app-1 Stopped |
| `LLM_MODE=record uv run pytest -k real_model` | 0 | 9 | ====================== 2 passed, 1682 deselected in 7.13s ====================== |
| `uv run python -m tools.evidence AC-00 --req EV-1 -- uv run python -m evaluation.questions` | 0 | 0 | docs/evidence/AC-00/run.json, exit code 0 |

After recording again, 208 of 210 files were the same, 0 were new.
