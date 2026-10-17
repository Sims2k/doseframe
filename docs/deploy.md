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

Roles are comma-separated: `editor`, `approver`, `admin`. The command asks for the password interactively (`-t` gives it a terminal). Without a terminal, set `DOSEFRAME_NEW_PASSWORD` for that command instead.

The image supplies `DOSEFRAME_DATABASE_URL` and seed-on-start itself (Dockerfile ENV).

`fly.toml` sets secure cookies, no development accounts and a disposable database.

## Vercel (web)

- Root directory: `apps/doseframe-hospital/web`
- Environment variable: `DOSEFRAME_API_URL=https://doseframe-api.fly.dev`
- Production branch: `main`

## Own server (private tailnet)

```bash
# create .env with DOSEFRAME_SECRET_KEY=… (required) and DOSEFRAME_WARD_ACCESS_TOKEN=… (optional)
docker compose up -d --build
tailscale serve --bg 3000
docker compose exec api doseframe-hospital create-user --username <name> --display-name '<Display Name>' --roles editor,approver
```

The `create-user` command asks for the password interactively, or reads `DOSEFRAME_NEW_PASSWORD` (`docker compose exec -e DOSEFRAME_NEW_PASSWORD=… api …`). `.env` holds a secret and is ignored by git and by the image build.

`compose.yaml` allows development accounts, because the server is only on the tailnet. Use `tailscale funnel` only as a fallback, and then:

- `DOSEFRAME_SEED_DEV_ACCOUNTS` is hardcoded to `"true"` in `compose.yaml`; edit it there to `"false"`.
- Changing the flag alone does not remove development accounts that are already seeded.
- To remove them, remove the `doseframe-data` volume (`docker compose down -v`), or rely on the disposable reset, which runs on the next start because the seed mode no longer matches.

## Reset

A schema bump or a seed mismatch resets the disposable database. A reset removes protocols, office accounts and history. Recreate the office accounts afterwards with `doseframe-hospital create-user` (see above).
