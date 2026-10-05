import { existsSync } from "node:fs";
import { defineConfig, devices } from "@playwright/test";

// The end-to-end smoke test runs the real stack: FastAPI on a fresh, seeded SQLite file, and
// the Next.js app in front of it. Only fictitious seed data is used.
const root = "../../..";
const db = "e2e-doseframe.sqlite3";
const preinstalled = "/opt/pw-browsers/chromium";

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
    {
      name: "chromium",
      use: {
        ...devices["Desktop Chrome"],
        launchOptions: existsSync(preinstalled) ? { executablePath: preinstalled } : {},
      },
    },
  ],
  webServer: [
    {
      command: `rm -f ${db} && DOSEFRAME_DATABASE_URL=sqlite:///${db} uv run --project ${root} doseframe-hospital seed && DOSEFRAME_DATABASE_URL=sqlite:///${db} DOSEFRAME_SECRET_KEY=e2e uv run --project ${root} doseframe-hospital serve --port 8100`,
      url: "http://127.0.0.1:8100/api/health",
      reuseExistingServer: false,
      timeout: 120_000,
    },
    {
      // rewrites() is evaluated at build time, so the backend URL must be set for the build.
      command: "pnpm exec next build && pnpm exec next start --port 3100",
      url: "http://127.0.0.1:3100",
      env: { DOSEFRAME_API_URL: "http://127.0.0.1:8100" },
      reuseExistingServer: false,
      timeout: 300_000,
    },
  ],
});
