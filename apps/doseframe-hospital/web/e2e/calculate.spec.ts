import { expect, test } from "@playwright/test";
import { startCalculation, withdrawVersion } from "./helpers";

/**
 * The prepare panel (V2-04, V2-08, V2-19, V2-20). The withdrawal test changes the shared database,
 * so it stays last in this file and runs in its own project after every other test.
 */

test("prepare panel: conversion, preparation, stock, live change, version only in details (AT-13, AT-22, AT-24)", async ({ page, context }) => {
  await context.grantPermissions(["clipboard-read", "clipboard-write"]);
  await startCalculation(page, { weight: "2,4", protocol: "Adrenalin < 10 kg" });
  await page.getByRole("button", { name: "Einheit: µg/kg/min" }).click();
  await page.getByRole("menuitemradio", { name: "µg/kg/h" }).click();
  await page.getByLabel("Dosis").fill("1,2");
  await expect(page.getByTestId("conversion")).toHaveText("= 0,02 µg/kg/min (Protokolleinheit)");
  await expect(page.getByTestId("rate")).toHaveText(/0,096 ml\/h/);
  const prep = page.getByTestId("preparation");
  for (const label of ["Produkt", "Menge", "Aufziehen", "Lösungsmittel", "Endvolumen", "Endkonzentration"]) {
    await expect(prep.getByText(label)).toBeVisible();
  }
  await expect(page.getByText(/Version \d/)).toBeHidden();
  await page.getByText("Details").click();
  await expect(page.getByText(/Version 1/)).toBeVisible();
  await page.getByLabel("Stammlösung").selectOption({ label: "Adrenalin 0,1 mg/ml (fictitious)" });
  await expect(prep.getByTestId("draw-volume")).toHaveText(/15 ml/);
  await page.getByRole("button", { name: "Kopieren" }).click();
  const copied = await page.evaluate(() => navigator.clipboard.readText());
  expect(copied).toContain("15 ml");
  expect(copied).toContain("Version 1");
  await page.getByLabel("Gewicht").fill("4,8");
  await expect(page.getByText("Neue Zubereitung")).toBeVisible();
  await expect(page.getByTestId("rate")).toHaveText(/0,192 ml\/h/);
});

test("grams: the request means grams and the line shows kg (AT-31)", async ({ page }) => {
  await startCalculation(page, { weight: "2,4", protocol: "Adrenalin < 10 kg", dose: "0,02" });
  const sent = page.waitForRequest((r) => r.url().endsWith("/api/calculations") && r.postDataJSON().weight.unit === "g");
  await page.getByRole("button", { name: "Einheit: kg" }).click();
  await page.getByRole("menuitemradio", { name: "g", exact: true }).click();
  await page.getByLabel("Gewicht").fill("2400");
  expect((await sent).postDataJSON().weight).toEqual({ value: "2400", unit: "g" });
  await expect(page.getByTestId("conversion").first()).toHaveText("= 2,4 kg (Protokolleinheit)");
});

test("result view switch converts only the view (AT-31)", async ({ page }) => {
  await startCalculation(page, { weight: "2,4", protocol: "Adrenalin < 10 kg", dose: "0,02" });
  await page.getByLabel("Pumpeneinstellung").fill("0,10");
  await page.getByTestId("dose-at-setting").getByRole("button", { name: "Einheit: µg/kg/min" }).click();
  await page.getByRole("menuitemradio", { name: "µg/kg/h" }).click();
  await expect(page.getByTestId("dose-at-setting")).toContainText("1,25 µg/kg/h");
  await expect(page.getByLabel("Dosis")).toHaveValue("0,02");
});

test("invalid input, a server block and print show no current numbers (AT-30)", async ({ page }) => {
  await startCalculation(page, { weight: "2,4", protocol: "Adrenalin < 10 kg", dose: "0,02" });
  await expect(page.getByTestId("rate")).toBeVisible();
  await page.getByLabel("Dosis").fill("");
  await expect(page.getByTestId("rate")).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Kopieren" })).toBeDisabled();
  await page.getByLabel("Dosis").fill("50");
  await expect(page.getByTestId("findings")).toBeVisible();
  await expect(page.getByTestId("rate")).toHaveCount(0);
  await page.emulateMedia({ media: "print" });
  await expect(page.getByText("Kein aktuelles Ergebnis")).toBeVisible();
  await expect(page.locator("[data-current='false']")).toBeHidden();
});

test("pump-setting what-if keeps the prescription; countercheck gets the current case", async ({ page }) => {
  await startCalculation(page, { weight: "2,4", protocol: "Adrenalin < 10 kg", dose: "0,02" });
  await page.getByLabel("Pumpeneinstellung").fill("0,10");
  await expect(page.getByTestId("dose-at-setting")).toHaveText(/0,0208/);
  await expect(page.getByLabel("Dosis")).toHaveValue("0,02");
  await page.getByRole("button", { name: "Gegenkontrolle" }).click();
  await expect(page.getByTestId("cross-dose")).toHaveText(/0,02 µg\/kg\/min/);
  await expect(page.getByTestId("cross-rate")).toHaveText(/0,096 ml\/h/);
});

const OTHER_PREPARATIONS = [
  { medication: "Example drug B (fictitious)", protocol: "Example B, individual preparation", dose: "0,1" },
  { medication: "Insulin (fictitious)", protocol: "Insulin, two-step preparation", dose: "0,05" },
];

for (const c of OTHER_PREPARATIONS) {
  test(`live change for ${c.protocol}`, async ({ page }) => {
    await startCalculation(page, { medication: c.medication, weight: "3", protocol: c.protocol, dose: c.dose });
    const before = await page.getByTestId("preparation").textContent();
    await page.getByLabel("Gewicht").fill("6");
    await expect(page.getByText("Neue Zubereitung")).toBeVisible();
    await expect(page.getByTestId("preparation")).not.toHaveText(before ?? "");
  });
}

// Keep last: it withdraws a seeded version.
test("withdrawal between requests clears the numbers (AT-30)", async ({ page, request }) => {
  await startCalculation(page, { weight: "2,4", protocol: "Adrenalin < 10 kg", dose: "0,02" });
  await expect(page.getByTestId("rate")).toBeVisible();
  await withdrawVersion(request, "Adrenalin < 10 kg");
  await page.getByLabel("Dosis").fill("0,03");
  await expect(page.getByTestId("unavailable")).toBeVisible();
  await expect(page.getByTestId("rate")).toHaveCount(0);
});
