# Deploying the test version

The API runs as a container (`Dockerfile`). The web app deploys separately. The API stores its data in SQLite on a volume at `/data`.

## Fly.io (API)

```bash
fly launch --no-deploy --copy-config
fly volumes create doseframe_data --size 1 --region fra
fly secrets set DOSEFRAME_SECRET_KEY=… DOSEFRAME_WARD_ACCESS_TOKEN=…
fly deploy
fly ssh console -C "doseframe-hospital create-user …"
```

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
```

`compose.yaml` allows development accounts, because the server is only on the tailnet. Use `tailscale funnel` only as a fallback, and then set `DOSEFRAME_SEED_DEV_ACCOUNTS=false`.

## Reset

A schema bump or a seed mismatch resets the disposable database. A reset removes protocols, office accounts and history. Recreate the office accounts afterwards with `doseframe-hospital create-user …`.
