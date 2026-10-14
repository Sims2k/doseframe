# Everyday commands. Python runs through uv, the web app through pnpm.
WEB := apps/doseframe-hospital/web
.PHONY: install lint format typecheck test arch check run run-web seed e2e

install:
	uv sync
	cd $(WEB) && pnpm install --frozen-lockfile

lint:
	uv run ruff check
	uv run ruff format --check
	cd $(WEB) && pnpm lint

format:
	uv run ruff check --fix
	uv run ruff format

typecheck:
	uv run ty check packages apps/doseframe-hospital/src apps/doseframe-hospital/tests
	cd $(WEB) && pnpm typecheck

test:
	uv run coverage run -m pytest
	uv run coverage report
	cd $(WEB) && pnpm test

arch:
	uv run lint-imports
	uv run pytest -q packages/doseframe/tests/test_architecture.py

check: lint typecheck arch test

# Development servers: API on :8000, web on :3000 (it forwards /api to the API).
run:
	uv run doseframe-hospital serve --reload

run-web:
	cd $(WEB) && pnpm dev

seed:
	uv run doseframe-hospital seed

# End-to-end smoke test on a fresh, seeded database, in German and English.
e2e:
	cd $(WEB) && pnpm e2e
