# Everyday commands. Each target is a thin wrapper around uv.
.PHONY: install lint format typecheck test arch check run seed

install:
	uv sync

lint:
	uv run ruff check
	uv run ruff format --check

format:
	uv run ruff check --fix
	uv run ruff format

typecheck:
	uv run ty check packages apps/doseframe-hospital/src apps/doseframe-hospital/tests

test:
	uv run coverage run -m pytest
	uv run coverage report

arch:
	uv run lint-imports
	uv run pytest -q packages/doseframe/tests/test_architecture.py

run:
	uv run doseframe-hospital serve --reload

seed:
	uv run doseframe-hospital seed

check: lint typecheck arch test
