import { expect, test } from "@playwright/test";
import { setInterfaceLanguage, startCalculation, startCheck } from "./helpers";

/** What the screens say about the data and the server (AT-11, V2-08, V2-15). */

test("urls never carry case values (AT-11)", async ({ page }) => {
  const urls: string[] = [];
  page.on("framenavigated", (f) => urls.push(f.url()));
  page.on("request", (r) => urls.push(r.url()));
  await startCalculation(page, { weight: "2,4", protocol: "Adrenalin 30 µg/ml · G 5 % · < 10 kg", dose: "0,02" });
  await startCheck(page, { weight: "2,4", protocol: "Adrenalin 30 µg/ml · G 5 % · < 10 kg", rate: "0,10", labelAmount: "1,5", labelVolume: "50", runningFor: "2" });
  expect(urls.length).toBeGreaterThan(0);
  for (const url of urls) expect(url).not.toMatch(/2[.,]4|0[.,]02|0[.,]10|weight=|dose=|rate=|running/);
});

test("labels: fictitious data, unconfirmed threshold, test-server banner", async ({ page }) => {
  await startCalculation(page, { weight: "2,4", protocol: "Adrenalin 30 µg/ml · G 5 % · < 10 kg", dose: "0,02" });
  await expect(page.getByText("Fiktive Testdaten")).toBeVisible();
  await page.getByText("Details").click();
  await expect(page.getByText(/Warnschwelle unbestätigt/)).toBeVisible();
});

test("labels in English: fictitious data and unconfirmed threshold", async ({ page }) => {
  await startCalculation(page, { weight: "2,4", protocol: "Adrenalin 30 µg/ml · G 5 % · < 10 kg", dose: "0,02", language: "en" });
  await expect(page.getByText("Fictitious test data")).toBeVisible();
  await page.getByText("Details").click();
  await expect(page.getByText(/Warnschwelle unbestätigt/)).toBeVisible();
});

for (const disposable of [true, false]) {
  test(`office banner follows /api/health (disposable: ${disposable})`, async ({ page }) => {
    await page.route("**/api/health", (route) =>
      route.fulfill({ json: { status: "ok", storage: "ok", disposable } }),
    );
    // The office needs a login; the page shares its cookies with this request context.
    const login = await page.request.post("/api/auth/login", {
      data: { username: "approver", password: "dev-approver-password" },
    });
    expect(login.ok()).toBe(true);
    await page.goto("/office");
    await setInterfaceLanguage(page, "Deutsch");
    await expect(page.getByRole("link", { name: /Adrenalin/ }).first()).toBeVisible();
    const banner = page.getByText("Testserver: Protokolle, Konten und Verlauf können bei einem Update zurückgesetzt werden.");
    await expect(banner).toHaveCount(disposable ? 1 : 0);
  });
}
