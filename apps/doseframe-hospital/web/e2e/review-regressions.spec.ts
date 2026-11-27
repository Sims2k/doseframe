import { expect, test } from "@playwright/test";
import { setInterfaceLanguage, startCalculation } from "./helpers";

test("starting another case clears the saved countercheck", async ({ page }) => {
  await startCalculation(page, { weight: "2.4", protocol: "Adrenalin 30 µg/ml · G 5 % · < 10 kg", dose: "0.02", language: "en" });
  await page.getByRole("button", { name: "Cross-check", exact: true }).click();
  await expect(page.getByTestId("cross-rate")).toBeVisible();
  await page.locator('a[href="/calculate"]').first().click();
  await page.locator('a[href="/cross-check"]').first().click();
  await expect(page.getByTestId("cross-rate")).toHaveCount(0);
  await expect(page.getByText("There is no calculation in this window.", { exact: false })).toBeVisible();
});

test("restored inputs wait for a new reply before copy or print", async ({ page }) => {
  await startCalculation(page, { weight: "2.4", protocol: "Adrenalin 30 µg/ml · G 5 % · < 10 kg", dose: "0.02", language: "en" });
  await expect(page.locator('[data-current="true"]')).toBeVisible();
  let release = () => {};
  const held = new Promise<void>((resolve) => { release = resolve; });
  await page.route("**/api/calculations", async (route) => {
    await held;
    await route.continue();
  });
  await page.getByLabel("Dose", { exact: true }).fill("");
  await expect(page.getByTestId("rate")).toHaveCount(0);
  await page.getByLabel("Dose", { exact: true }).fill("0.02");
  // Check immediately, before the debounce can start the new request.
  expect(await page.getByRole("button", { name: "Copy", exact: true }).isDisabled()).toBe(true);
  await expect(page.getByRole("button", { name: "Copy", exact: true })).toBeDisabled();
  await expect(page.getByRole("button", { name: "Print", exact: true })).toBeDisabled();
  await expect(page.locator('[data-current="true"]')).toHaveCount(0);
  release();
  await expect(page.getByRole("button", { name: "Copy", exact: true })).toBeEnabled();
});

for (const { path, medication, protocol, single } of [
  { path: "/calculate", medication: "Adrenalin", protocol: "Adrenalin 30 µg/ml · G 5 % · < 10 kg", single: false },
  { path: "/check", medication: "Adrenalin", protocol: "Adrenalin 30 µg/ml · G 5 % · < 10 kg", single: false },
  { path: "/calculate", medication: "Coffeincitrat", protocol: "Coffeincitrat 20 mg/ml · 1-ml-Spritze · < 10 kg", single: true },
]) {
  test(`initial grams survive matching and the ${protocol} panel at ${path}`, async ({ page }) => {
    await page.goto(path);
    await setInterfaceLanguage(page, "English");
    await page.getByRole("radio", { name: medication, exact: true }).click();
    await page.getByRole("button", { name: "Unit: kg", exact: true }).click();
    await page.getByRole("menuitemradio", { name: "g", exact: true }).click();
    await page.getByLabel("Weight", { exact: true }).fill("760");
    const matching = page.waitForRequest((r) => r.url().endsWith("/api/protocol-matches"));
    await page.getByRole("button", { name: /Continue/ }).click();
    expect((await matching).postDataJSON().weight).toEqual({ value: "760", unit: "g" });
    await page.locator('[data-slot="item"]').filter({ has: page.locator(`[data-protocol="${protocol}"]`) })
      .getByRole("button", { name: "Use this version" }).click();
    if (path === "/check") {
      await page.getByLabel("Drug amount on the label").fill("1.5");
      await page.getByLabel("Final volume on the label").fill("50");
      await page.getByRole("button", { name: "Continue", exact: true }).click();
    }
    await expect(page.getByLabel("Weight", { exact: true })).toHaveValue("760");
    const endpoint = path === "/check" ? "/api/reverse-checks" : single ? "/api/single-dose-calculations" : "/api/calculations";
    const calculation = page.waitForRequest((r) => r.url().endsWith(endpoint));
    await page.getByLabel(path === "/check" ? "Rate on the pump" : single ? "Daily dose" : "Dose", { exact: true }).fill(single ? "10" : "0.02");
    expect((await calculation).postDataJSON().weight).toEqual({ value: "760", unit: "g" });
    await expect(page.getByTestId("conversion").first()).toHaveText("= 0.76 kg (protocol unit)");
  });
}
