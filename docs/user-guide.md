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
