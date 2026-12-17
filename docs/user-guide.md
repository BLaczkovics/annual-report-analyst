# User guide

One section for each thing a person can do. It grows with the project.

## Check the code

**What it does.** Runs lint, type check, all tests and the proof check, with the same locked versions as CI. It needs no GPU, no model and no downloaded reports.

**How to operate it.** Install [uv](https://docs.astral.sh/uv/getting-started/installation/), then run:

```bash
make check
```

**What you should see.** No error, and `passed` in the last line of the tests. Tests that need the downloaded reports are skipped if `data/raw/` is empty.

**Proof.** The CI run on each pull request.

## Set the model

**What it does.** All access to the language model goes through one client. It reads its settings from environment variables:

| Variable | Default | Meaning |
|---|---|---|
| `LLM_MODE` | `live` | `live` asks Ollama, `record` also stores each response, `replay` reads stored responses and needs no model |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | where Ollama runs |
| `LLM_MODEL` | `qwen3:8b` | model tag |
| `LLM_CONTEXT` | `8192` | context length in tokens |
| `LLM_MAX_TOKENS` | `1024` | longest answer in tokens |
| `LLM_SEED` | `7` | fixed seed |
| `LLM_TIMEOUT` | `300` | seconds to wait for an answer |
| `LLM_RECORDINGS` | `tests/recordings` | folder of the stored responses |

**How to operate it.** Set a variable before the command, for example `LLM_MODE=replay`.

**What you should see.** In replay mode, a request that was never recorded, or that has changed since, stops with a message that names the prompt. It is never answered from an old recording.

**Record again.** Tests that use the real model replay by default. After a change of prompt, start Ollama and run the tests that failed once in record mode, then commit the new files in `tests/recordings/`:

```bash
LLM_MODE=record uv run pytest -k real_model
```

**Proof.** `tests/unit/test_llm.py`, and [a run against the real model](evidence/T06/live.txt).

## See what is proven

**What it does.** `docs/verification.md` lists every requirement with its task, tests, stored proof and result. A requirement is called *passed* only when every task covering it is done and the proof is there.

**How to operate it.** Open [verification.md](verification.md), pick a row and follow the link to the proof. To write the page again after a change:

```bash
make page
```

To run a command and keep its output as proof:

```bash
uv run python -m tools.evidence AC-00 --req XX-1 -- <command>
```

**What you should see.** A folder under `docs/evidence/` with the output and a `run.json`, which holds date, commit, command, configuration and hardware.

**Proof.** `tests/unit/test_verification.py` and `tests/unit/test_evidence.py`.
