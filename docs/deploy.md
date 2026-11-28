# Deploying the test version

The API runs as a container (`Dockerfile`). The web app deploys separately. The API stores its data in SQLite on a volume at `/data`.

## Fly.io (API)

```bash
fly launch --no-deploy --copy-config
fly volumes create doseframe_data --size 1 --region fra
fly secrets set DOSEFRAME_SECRET_KEY=… DOSEFRAME_WARD_ACCESS_TOKEN=…
fly deploy
fly ssh console -t -C "doseframe-hospital create-user --username <name> --display-name '<Display Name>' --roles editor,approver"
```

Roles are comma-separated: `editor`, `approver`, `admin`. The command asks for the password interactively (`-t` gives it a terminal). Without a terminal, pass the password inside the remote command, because `fly ssh console` does not forward local environment variables: `fly ssh console -C "env DOSEFRAME_NEW_PASSWORD=… doseframe-hospital create-user …"`.

The image supplies `DOSEFRAME_DATABASE_URL` and seed-on-start itself (Dockerfile ENV).

`fly.toml` sets secure cookies, no development accounts and a disposable database.

## Vercel (web)

- Root directory: `apps/doseframe-hospital/web`
- Environment variable: `DOSEFRAME_API_URL=https://doseframe-api.fly.dev`
- Production branch: `main`. Vercel deploys every merge to `main` by itself; the Fly API does not. After a merge that changes the API or the seed, run `fly deploy` too, or the new web app talks to the old API.

## Own server (private tailnet)

```bash
# create .env with DOSEFRAME_SECRET_KEY=… (required) and DOSEFRAME_WARD_ACCESS_TOKEN=… (optional)
docker compose up -d --build
tailscale serve --bg 3000
docker compose exec api doseframe-hospital create-user --username <name> --display-name '<Display Name>' --roles editor,approver
```

The `create-user` command asks for the password interactively, or reads `DOSEFRAME_NEW_PASSWORD` (`docker compose exec -e DOSEFRAME_NEW_PASSWORD=… api …`). `.env` holds a secret and is ignored by git and by the image build.

`compose.yaml` allows development accounts, because the server is only on the tailnet. Use `tailscale funnel` only as a fallback, and then:

- `DOSEFRAME_SEED_DEV_ACCOUNTS` is hardcoded to `"true"` in `compose.yaml`; edit it there to `"false"` and restart (`docker compose up -d`).
- On the disposable database, the next start finds development accounts under a bootstrap configuration, resets the database and reseeds it without them. The reset also removes protocols, office accounts and history.
- Recreate the office accounts afterwards with `create-user` (see above).
- A database that is not disposable refuses to start instead (`SeedStateError`).
- Manual alternative: `docker compose down -v` removes the `doseframe-data` volume.

## Reset

A schema bump, a seed mismatch or a change to the seed content (`SEED_VERSION` in `seed/loader.py`) resets the disposable database. A database that is not disposable refuses to start and `SeedStateError` names the mark found and the mark configured. A reset removes protocols, office accounts and history. Recreate the office accounts afterwards with `doseframe-hospital create-user` (see above).
