import { existsSync } from "node:fs";
import { defineConfig, devices } from "@playwright/test";

// The end-to-end smoke test runs the real stack: FastAPI on a fresh, seeded SQLite file, and
// the Next.js app in front of it. Only fictitious seed data is used.
const root = "../../..";
const db = "e2e-doseframe.sqlite3";
const preinstalled = "/opt/pw-browsers/chromium";
const browser = {
  ...devices["Desktop Chrome"],
  launchOptions: existsSync(preinstalled) ? { executablePath: preinstalled } : {},
};
/** Tests that change the seeded data other tests rely on. */
const CHANGES_SEED = /withdrawal between requests/;

export default defineConfig({
  testDir: "./e2e",
  timeout: 60_000,
  fullyParallel: false,
  workers: 1,
  reporter: [["list"]],
  use: {
    baseURL: "http://127.0.0.1:3100",
    trace: "retain-on-failure",
  },
  projects: [
    { name: "chromium", use: browser, grepInvert: CHANGES_SEED },
    // Withdrawing a seeded version changes the shared database, so that test runs after all others.
    { name: "after-all", use: browser, grep: CHANGES_SEED, dependencies: ["chromium"] },
  ],
  webServer: [
    {
      // Env via `env` and file removal via node, so the command also runs under cmd.exe on Windows.
      command: `node -e "require('fs').rmSync('${db}', { force: true })" && uv run --project ${root} doseframe-hospital seed && uv run --project ${root} doseframe-hospital serve --port 8100`,
      env: { DOSEFRAME_DATABASE_URL: `sqlite:///${db}`, DOSEFRAME_SECRET_KEY: "e2e" },
      url: "http://127.0.0.1:8100/api/health",
      reuseExistingServer: false,
      timeout: 120_000,
    },
    {
      // rewrites() is evaluated at build time, so the backend URL must be set for the build.
      // `pnpm e2e` puts node_modules/.bin on PATH, so `next` resolves without pnpm itself.
      command: "next build && next start --port 3100",
      url: "http://127.0.0.1:3100",
      env: { DOSEFRAME_API_URL: "http://127.0.0.1:8100" },
      reuseExistingServer: false,
      timeout: 300_000,
    },
  ],
});
