# Doseframe web

The interface of the hospital instance: Next.js (App Router), React, Tailwind CSS, shadcn/ui
components, react-i18next in English and German. It never calculates: it parses input, calls
the API and shows the result. Case values live in memory only; `localStorage` keeps just the
interface language and, if the person opts in, their username.

> **Study project, not a medical device.**

## Running it

From the repository root: `make run` starts the API, `make run-web` this app on
http://localhost:3000. Requests to `/api` are forwarded to `DOSEFRAME_API_URL` (default
`http://127.0.0.1:8000`); Next.js reads it when it builds.

```sh
pnpm dev          # development server
pnpm lint         # ESLint
pnpm typecheck    # route types and tsc
pnpm test         # Vitest (number parsing, dates, JSON paths, initials, translations)
pnpm e2e          # Playwright on a fresh seeded database (also: make e2e)
```

## Where things are

| Path | What it is |
|---|---|
| `src/app/calculate`, `check`, `cross-check` | The bedside flows (behind the optional ward code, `components/ward-gate.tsx`) |
| `src/app/login`, `src/app/office` | Sign-in, the protocol office (overview, version page, accounts) |
| `src/components/flows` | Steps shared by the bedside flows and their state hook |
| `src/components/office` | Office pieces: the protocol form, reference cases, the version page parts in `version/` |
| `src/components/ui` | shadcn/ui components, taken from the official repository |
| `src/lib` | API client and types, number and date formatting, JSON paths, hint topics |
| `src/locales` | `en.json` and `de.json`; a test keeps their keys identical |

Errors from the API are shown by their `code` through `errors.*` in the locale files, never by
the backend's English message. The conventions for hints, toasts, dialogs and the keyboard flow
are in Section 10 of the [specification](../../../docs/spec/implementation-spec.md).
