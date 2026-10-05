# doseframe-hospital

The Doseframe instance for one hospital: a FastAPI backend with SQLite storage, accounts, the
fictitious seed data, and the Next.js interface in [`web/`](web/README.md).

> **Study project, not a medical device.** All protocol data is fictitious.

| Path | Ring | What it is |
|---|---|---|
| `src/doseframe_hospital/adapters/api` | 3 | Routers, request models, presenters (domain results to JSON), error mapping, session helpers |
| `src/doseframe_hospital/adapters/persistence` | 3 | `SqlProtocolRepository`, `SqlUserDirectory`, `AccountAdministration`, the content codec, the tables |
| `src/doseframe_hospital/seed` | 4 | The fictitious protocols and development accounts, loaded through the protocol office |
| `src/doseframe_hospital/infrastructure` | 4 | Settings, the database engine, `DoseframeContainer` (composition root), the app factory, the CLI |
| `tests` | | API, repository, privacy (AT-11) and CLI tests |

The routers only translate between HTTP and the library's use cases: who may do what is decided
by `ProtocolOffice` and the domain, and by `AccountAdministration` for accounts. The full API is
listed in Section 9.3 of the [specification](../../docs/spec/implementation-spec.md).

## Command line

```sh
uv run doseframe-hospital serve [--host 127.0.0.1] [--port 8000] [--reload]
uv run doseframe-hospital seed            # only on an empty database
uv run doseframe-hospital create-user --username lead --display-name "Ward lead" --roles admin
```

`create-user` takes the password from `DOSEFRAME_NEW_PASSWORD` or asks for it. The settings are
listed in the [root README](../../README.md#running-it).

## Logs

The access log holds method, path, status and duration only; request bodies, query strings and
client addresses are never logged, and errors are logged by type (AT-11).
