.PHONY: check format lint types test

# Everything CI runs, with the locked versions.
check: lint types test

lint:
	uv run --locked ruff check .
	uv run --locked ruff format --check .

types:
	uv run --locked mypy

test:
	uv run --locked pytest

format:
	uv run --locked ruff check --fix .
	uv run --locked ruff format .
