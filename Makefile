# Everyday commands. Python runs through uv, the web app through pnpm.
WEB := apps/doseframe-hospital/web
.PHONY: install lint format typecheck test arch check run run-web seed e2e release-build release-smoke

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
	uv run python -m pytest --doctest-glob='README.md' packages/doseframe/README.md -q
	uv run python -m pytest tests/release -q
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

# Hatchling includes parent VCS ignore files in sdists. Stage the package in
# isolation to keep repository-level configuration out of the distribution.
release-build:
	@set -eu; \
	  test -n "$(DIST)"; \
	  source=$$(mktemp -d); \
	  trap 'rm -rf "$$source"' EXIT; \
	  cp -R packages/doseframe/src packages/doseframe/pyproject.toml \
	    packages/doseframe/README.md packages/doseframe/LICENSE "$$source/"; \
	  uv build "$$source" --no-create-gitignore --out-dir "$(abspath $(DIST))"

# Pass an absolute CANDIDATE path, or a doseframe==VERSION pin and INDEX_URL.
release-smoke:
	@set -eu; \
	  smoke=$$(mktemp -d); \
	  trap 'rm -rf "$$smoke"' EXIT; \
	  cp packages/doseframe/README.md "$$smoke/README.md"; \
	  cd "$$smoke"; \
	  unset UV_INDEX UV_DEFAULT_INDEX UV_INDEX_URL UV_EXTRA_INDEX_URL UV_FIND_LINKS UV_NO_INDEX; \
	  uv --no-config venv --python 3.13 .venv; \
	  uv --no-config pip install --python .venv/bin/python --default-index https://pypi.org/simple pytest; \
	  uv --no-config pip install --no-cache --no-deps --python .venv/bin/python \
	    --default-index "$(or $(INDEX_URL),https://pypi.org/simple)" "$(CANDIDATE)"; \
	  env -u PYTHONPATH .venv/bin/python -I -c 'from importlib.metadata import distribution; from pathlib import Path; import sys, doseframe; d = distribution("doseframe"); assert d.version == doseframe.__version__ == sys.argv[1]; assert not d.requires; assert Path(doseframe.__file__).with_name("py.typed").is_file()' "$(VERSION)"; \
	  env -u PYTHONPATH .venv/bin/python -I -m pytest --doctest-glob='README.md' README.md -q
