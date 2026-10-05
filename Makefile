# Everyday commands. Each target is a thin wrapper around uv.
.PHONY: install lint format typecheck test arch check

install:
	uv sync

lint:
	uv run ruff check
	uv run ruff format --check

format:
	uv run ruff check --fix
	uv run ruff format

typecheck:
	uv run ty check packages/doseframe/src packages/doseframe/tests

test:
	uv run coverage run -m pytest
	uv run coverage report

arch:
	uv run lint-imports

check: lint typecheck arch test
