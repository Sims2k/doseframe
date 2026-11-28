# Doseframe

A transparent, unit-safe dose calculation framework for perfusors (syringe pumps) and divided
daily doses, and its instance for one hospital's neonatology unit.

> **Study project, not a medical device.** All protocol data in this repository is fictitious.
> Nothing here may be used to guide the treatment of a patient.

Doseframe turns a prescribed dose into a syringe preparation and a pump rate, or a daily dose into
a drawable single dose, shows every step with its unit, checks a running pump in reverse, and
governs the protocols those calculations use with four-eyes approval. Where a pump or syringe can
only be set in steps, it offers the two neighbouring steps and leaves the choice to a person.
Protocol names are generated from their content (`Adrenalin 30 µg/ml · G 5 % · < 10 kg`), and a
small `V1` badge shows the version. The design is in [`docs/spec/implementation-spec.md`](docs/spec/implementation-spec.md);
the background, interviews and diagrams are in [`docs/`](docs/README.md).

## Layout

| Path | What it is |
|---|---|
| `packages/doseframe` | The framework: a typed Python library with no runtime dependencies (Clean Architecture rings 1 and 2). |
| `apps/doseframe-hospital` | The instance: FastAPI backend, SQLite storage, accounts and fictitious seed data (rings 3 and 4). |
| `apps/doseframe-hospital/web` | The Next.js interface (German, English and a Brazilian Portuguese preview). |
| `docs/` | Specification, documentation, research material, presentations. |

The framework's five hot-spots are `CalculationStrategy` (with `SingleDoseStrategy` for single
doses), `RoundingPolicy`, `PreparationScheme`, `Check` and `ProtocolRepository`. It ships standard
concentration, individual and two-step preparation, the divided daily dose, the `NoAutoRounding`
default, `NearestStepRounding` and `ChooseStep`, and the mandatory unit and limit checks. The
hospital implements storage.

## Running it

Requirements: [uv](https://docs.astral.sh/uv/), Node.js 22 and pnpm.

```sh
make install          # Python environment and web dependencies
make seed             # a local SQLite database with 25 fictitious protocols and demo accounts
make run              # API on http://127.0.0.1:8000
make run-web          # interface on http://localhost:3000 (forwards /api to the API)
```

Demo accounts for the protocol office (development only): `editor` / `dev-editor-password`,
`editor2` / `dev-editor2-password`, `approver` / `dev-approver-password`,
`admin` / `dev-admin-password`. Sign in at `/login`; `admin` manages accounts only and holds no
protocol role. Create real accounts with
`uv run doseframe-hospital create-user --username … --display-name … --roles editor,approver`
(the password comes from `DOSEFRAME_NEW_PASSWORD` or a prompt).

There are no database migrations yet. The database file records its schema version, and the app
refuses to start on a file from an older version. Then delete the local `doseframe.sqlite3` and
run `make seed` again.

Sign-in and the ward code allow five failed attempts per address within 15 minutes. Signing out
ends the session for every copy of the cookie. Live sessions are held in memory, so a restart
signs everyone out.

Configuration is by environment variables, all prefixed `DOSEFRAME_`: `DATABASE_URL`,
`SECRET_KEY` (set it in any shared deployment), `WARD_ACCESS_TOKEN` (optional shared ward code for
the calculator; the bedside screens then ask for it once per session), `FALLBACK`,
`SESSION_IDLE_MINUTES`, `SECURE_COOKIES`, `TIMEZONE`, `CORS_ORIGINS` (comma-separated, only
needed when the web app is served from another origin), `DISPOSABLE_DATABASE` (default `false`).
With `DISPOSABLE_DATABASE=true`, a SQLite file with an older schema version is deleted and
recreated at start-up, which removes all protocols, office accounts and history. A newer schema,
a non-SQLite database or an in-memory database is never reset, and without the flag an older
schema is refused with its data kept. Use it for test data only. The web app
reads `DOSEFRAME_API_URL` **at build time**, because Next.js evaluates rewrites when it builds.

## Checks

```sh
make check            # Ruff, ty, ESLint, tsc, import contracts, pytest with coverage, Vitest
make e2e              # Playwright on a fresh seeded database, in German and English
```

Every change must pass these. The import contracts keep the rings: the library imports no web
or database code, the app uses only the library's public API, and adapters never import the
infrastructure. An AST test forbids choosing behaviour by the kind of a plug-in. GitHub Actions
(`.github/workflows/ci.yml`) runs the same checks in a Python, a web and an end-to-end job on branch
pushes, pull requests and version-tag release runs.

## Test version for clinicians

The hosted test version is https://doseframe.vercel.app (web on Vercel, API on Fly.io at
https://doseframe-api.fly.dev, a disposable SQLite database with fictitious data). The bedside
screens need the ward code; the protocol office needs a personal account. The guide and answer
form for testers are in [`docs/clinical-testing/`](docs/clinical-testing/README.md), and
[`docs/deploy.md`](docs/deploy.md) explains how to deploy and reset it. Vercel deploys `main`
on its own; the API is deployed with `fly deploy`.

## Framework releases

The framework is published on PyPI as [`doseframe`](https://pypi.org/project/doseframe/). See the
[release runbook](docs/releases.md) for staging, promotion and recovery.
