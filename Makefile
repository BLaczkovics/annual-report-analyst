.PHONY: check lint types test proof format page reranker

# Everything CI runs, with the locked versions.
check: lint types test proof

lint:
	uv run --locked ruff check .
	uv run --locked ruff format --check .

types:
	uv run --locked mypy

test:
	uv run --locked pytest

# Fails if a finished requirement has no proof, or docs/verification.md is out of date.
proof:
	uv run --locked python -m tools.verification --check

# Run the tests and write docs/verification.md again.
page: test
	uv run --locked python -m tools.verification

format:
	uv run --locked ruff check --fix .
	uv run --locked ruff format .

# Download the reranker, to run the app or record answers outside Docker. Tests do not need it.
reranker:
	docker build --target reranker --output type=local,dest=models/ms-marco-minilm-l6 .
