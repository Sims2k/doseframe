import { expect, test } from "@playwright/test";
import { startCalculation, withdrawVersion } from "./helpers";

/**
 * The prepare panel (V2-04, V2-08, V2-19, V2-20). The withdrawal test changes the shared database,
 * so it stays last in this file and runs in its own project after every other test.
 */

test("prepare panel: conversion, preparation, stock, live change, version only in details (AT-13, AT-22, AT-24)", async ({ page, context }) => {
  await context.grantPermissions(["clipboard-read", "clipboard-write"]);
  await startCalculation(page, { weight: "2,4", protocol: "Adrenalin 30 µg/ml · G 5 % · < 10 kg" });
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
  await expect(page.getByText(/· V1\b/)).toBeVisible();
  await page.getByLabel("Stammlösung").selectOption({ label: "Adrenalin 0,1 mg/ml (fictitious)" });
  await expect(prep.getByTestId("draw-volume")).toHaveText(/15 ml/);
  await page.getByRole("button", { name: "Kopieren" }).click();
  const copied = await page.evaluate(() => navigator.clipboard.readText());
  expect(copied).toContain("15 ml");
  expect(copied).toContain("· V1");
  await page.getByLabel("Gewicht").fill("4,8");
  await expect(page.getByText("Neue Zubereitung")).toBeVisible();
  await expect(page.getByTestId("rate")).toHaveText(/0,192 ml\/h/);
});

test("prepare panel in English: result, previous result while pending, version only in details", async ({ page }) => {
  await startCalculation(page, { weight: "2.4", protocol: "Adrenalin 30 µg/ml · G 5 % · < 10 kg", dose: "0.02", language: "en" });
  await expect(page.getByTestId("rate")).toHaveText(/0\.096 ml\/h/);
  const prep = page.getByTestId("preparation");
  for (const label of ["Product", "Amount", "Draw up", "Diluent", "Final volume", "Final concentration"]) {
    await expect(prep.getByText(label)).toBeVisible();
  }
  await expect(page.getByText(/version \d/i)).toBeHidden();
  await page.getByText("Details").click();
  await expect(page.getByText(/· V1$/)).toBeVisible(); // the trace line (V3-12)
  let release = () => {};
  const held = new Promise<void>((resolve) => {
    release = resolve;
  });
  await page.route("**/api/calculations", async (route) => {
    await held;
    await route.continue();
  });
  await page.getByLabel("Dose", { exact: true }).fill("0.03");
  const previous = page.getByRole("group", { name: "previous result" });
  await expect(previous.getByTestId("rate")).toHaveText(/0\.096 ml\/h/);
  await expect(page.locator("[data-current='true']")).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Copy" })).toBeDisabled();
  await expect(page.getByRole("button", { name: "Print", exact: true })).toBeDisabled();
  await page.emulateMedia({ media: "print" });
  await expect(page.locator("[data-current='false']")).toBeHidden();
  await expect(page.getByText("No current result")).toBeVisible();
  await page.emulateMedia({ media: "screen" });
  release();
  await expect(page.locator("[data-current='true']").getByTestId("rate")).toHaveText(/0\.144 ml\/h/);
  await expect(page.getByRole("button", { name: "Copy" })).toBeEnabled();
});

test("grams: the request means grams and the line shows kg (AT-31)", async ({ page }) => {
  await startCalculation(page, { weight: "2,4", protocol: "Adrenalin 30 µg/ml · G 5 % · < 10 kg", dose: "0,02" });
  const sent = page.waitForRequest((r) => r.url().endsWith("/api/calculations") && r.postDataJSON().weight.unit === "g" && r.postDataJSON().weight.value === "2400");
  await page.getByRole("button", { name: "Einheit: kg" }).click();
  await page.getByRole("menuitemradio", { name: "g", exact: true }).click();
  await page.getByLabel("Gewicht").fill("2400");
  expect((await sent).postDataJSON().weight).toEqual({ value: "2400", unit: "g" });
  await expect(page.getByTestId("conversion").first()).toHaveText("= 2,4 kg (Protokolleinheit)");
});

test("result view switch converts only the view (AT-31)", async ({ page }) => {
  await startCalculation(page, { weight: "2,4", protocol: "Adrenalin 30 µg/ml · G 5 % · < 10 kg", dose: "0,02" });
  await page.getByLabel("Pumpeneinstellung").fill("0,10");
  await page.getByTestId("dose-at-setting").getByRole("button", { name: "Einheit: µg/kg/min" }).click();
  await page.getByRole("menuitemradio", { name: "µg/kg/h" }).click();
  await expect(page.getByTestId("dose-at-setting")).toContainText("1,25 µg/kg/h");
  await expect(page.getByLabel("Dosis")).toHaveValue("0,02");
});

test("invalid input, a server block and print show no current numbers (AT-30)", async ({ page }) => {
  await startCalculation(page, { weight: "2,4", protocol: "Adrenalin 30 µg/ml · G 5 % · < 10 kg", dose: "0,02" });
  await expect(page.getByTestId("rate")).toBeVisible();
  await page.getByLabel("Dosis").fill("");
  await expect(page.getByTestId("rate")).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Kopieren" })).toBeDisabled();
  await page.getByLabel("Dosis").fill("50");
  await expect(page.getByTestId("findings")).toBeVisible();
  await expect(page.getByTestId("rate")).toHaveCount(0);
  await page.emulateMedia({ media: "print" });
  await expect(page.getByText("Kein aktuelles Ergebnis")).toBeVisible();
  // A blocked reply leaves no earlier result on the page at all.
  await expect(page.locator("[data-current]")).toHaveCount(0);
});

test("the previous result while the next is calculated is muted, not exported and not printed (AT-30)", async ({ page }) => {
  await startCalculation(page, { weight: "2,4", protocol: "Adrenalin 30 µg/ml · G 5 % · < 10 kg", dose: "0,02" });
  await expect(page.getByTestId("rate")).toHaveText(/0,096 ml\/h/);
  // Hold the next request so the earlier result stays on screen while it is pending.
  let release = () => {};
  const held = new Promise<void>((resolve) => {
    release = resolve;
  });
  await page.route("**/api/calculations", async (route) => {
    await held;
    await route.continue();
  });
  await page.getByLabel("Dosis").fill("0,03");
  const previous = page.getByRole("group", { name: "vorheriges Ergebnis" });
  await expect(previous).toBeVisible();
  await expect(previous.getByTestId("rate")).toHaveText(/0,096 ml\/h/);
  await expect(page.locator("[data-current='true']")).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Kopieren" })).toBeDisabled();
  await expect(page.getByRole("button", { name: "Drucken", exact: true })).toBeDisabled();
  await page.emulateMedia({ media: "print" });
  await expect(page.locator("[data-current='false']")).toHaveCount(1);
  await expect(page.locator("[data-current='false']")).toBeHidden();
  await expect(page.getByText("Kein aktuelles Ergebnis")).toBeVisible();
  await page.emulateMedia({ media: "screen" });
  release();
  await expect(page.locator("[data-current='true']").getByTestId("rate")).toHaveText(/0,144 ml\/h/);
  await expect(page.locator("[data-current='false']")).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Kopieren" })).toBeEnabled();
});

test("pump-setting what-if keeps the prescription; countercheck gets the current case", async ({ page }) => {
  await startCalculation(page, { weight: "2,4", protocol: "Adrenalin 30 µg/ml · G 5 % · < 10 kg", dose: "0,02" });
  await page.getByLabel("Pumpeneinstellung").fill("0,10");
  await expect(page.getByTestId("dose-at-setting")).toHaveText(/0,0208/);
  await expect(page.getByLabel("Dosis")).toHaveValue("0,02");
  // An unreadable setting is not dropped from the request: no current result remains.
  await page.getByLabel("Pumpeneinstellung").fill("0,1x");
  await expect(page.getByTestId("rate")).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Kopieren" })).toBeDisabled();
  await page.getByLabel("Pumpeneinstellung").fill("0,10");
  await expect(page.getByTestId("dose-at-setting")).toHaveText(/0,0208/);
  await page.getByRole("button", { name: "Gegenkontrolle" }).click();
  await expect(page.getByTestId("cross-dose")).toHaveText(/0,02 µg\/kg\/min/);
  await expect(page.getByTestId("cross-rate")).toHaveText(/0,096 ml\/h/);
  // The bedside table names the protocol only; the version is in the folded details.
  await expect(page.getByText(/Version \d/)).toBeHidden();
  await page.getByText("Details").click();
  await expect(page.getByText(/· V1\b/)).toBeVisible();
});

const OTHER_PREPARATIONS = [
  { medication: "Example drug B", protocol: "Example drug B 6 µg/kg/ml · NaCl 0,9 % · alle Gewichte", dose: "0,1" },
  { medication: "Insulin", protocol: "Insulin 0,1 IU/kg/ml · NaCl 0,9 % · alle Gewichte", dose: "0,05" },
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
  await startCalculation(page, { weight: "2,4", protocol: "Adrenalin 30 µg/ml · G 5 % · < 10 kg", dose: "0,02" });
  await expect(page.getByTestId("rate")).toBeVisible();
  await withdrawVersion(request, "Adrenalin 30 µg/ml · G 5 % · < 10 kg");
  await page.getByLabel("Dosis").fill("0,03");
  await expect(page.getByTestId("unavailable")).toBeVisible();
  await expect(page.getByTestId("rate")).toHaveCount(0);
});

test("switching midazolam strengths keeps the prescription and clears the pump setting", async ({ page }) => {
  await startCalculation(page, {
    medication: "Midazolam", weight: "2", protocol: "Midazolam 1 mg/ml · NaCl 0,9 % · < 10 kg", language: "en",
  });
  await page.getByRole("button", { name: "Unit: mg/kg/h" }).click();
  await page.getByRole("menuitemradio", { name: "µg/kg/min", exact: true }).click();
  await page.getByLabel("Dose", { exact: true }).fill("0.5");
  await expect(page.getByTestId("rate")).toContainText("0.06");
  await page.getByLabel("Pump setting", { exact: true }).fill("0.06");
  await page.keyboard.press("Escape");
  await page.locator("[data-slot=item]").filter({ has: page.locator('[data-protocol="Midazolam 2 mg/ml · NaCl 0,9 % · < 10 kg"]') })
    .getByRole("button", { name: "Use this version" }).click();
  await expect(page.getByLabel("Dose", { exact: true })).toHaveValue("0.5");
  await expect(page.getByRole("button", { name: "Unit: µg/kg/min" })).toBeVisible();
  await expect(page.getByLabel("Pump setting", { exact: true })).toHaveValue("");
  await expect(page.getByTestId("rate")).toContainText("0.03");
});

test("the fictitious syringe label prints on one 62 by 29 mm page", async ({ page }, info) => {
  await startCalculation(page, { weight: "2.4", protocol: "Adrenalin 30 µg/ml · G 5 % · < 10 kg", dose: "0.02", language: "en" });
  await page.evaluate(() => { window.print = () => {}; });
  await page.getByRole("button", { name: "Print syringe label" }).click();
  await page.emulateMedia({ media: "print" });
  const label = page.getByTestId("syringe-label");
  await expect(label).toContainText("FICTITIOUS");
  await expect(label).toContainText("No setting confirmed");
  await expect(label).toContainText("0.096 ml/h");
  await expect(label).toContainText("Chosen by");
  await expect(label).toContainText("Checked by");
  expect(await label.evaluate((el) =>
    el.scrollHeight <= el.clientHeight + 1 && el.scrollWidth <= el.clientWidth + 1,
  )).toBe(true);
  const pdf = (await page.pdf({ path: info.outputPath("syringe-label.pdf"), preferCSSPageSize: true })).toString("latin1");
  expect(pdf.match(/\/Type\s*\/Page\b/g)).toHaveLength(1);
  const mediaBox = pdf.match(/\/MediaBox\s*\[\s*0\s+0\s+([\d.]+)\s+([\d.]+)\s*\]/);
  expect(mediaBox).not.toBeNull();
  const width = Number(mediaBox![1]) * 25.4 / 72;
  const height = Number(mediaBox![2]) * 25.4 / 72;
  expect(Math.abs(width - 62)).toBeLessThan(0.5);
  expect(Math.abs(height - 29)).toBeLessThan(0.5);
  await page.evaluate(() => window.dispatchEvent(new Event("afterprint")));
  await page.emulateMedia({ media: "screen" });
  await expect(page.getByRole("button", { name: "Print", exact: true })).toBeEnabled();
});

test("another protocol can be chosen without retyping a compatible dose (V3-05)", async ({ page }) => {
  await startCalculation(page, { medication: "Midazolam", weight: "2", protocol: "Midazolam 2 mg/ml · NaCl 0,9 % · < 10 kg", dose: "0,1" });
  await expect(page.locator('[data-current="true"]').getByTestId("rate")).toContainText("0,1 ml/h");
  await page.getByRole("button", { name: /Anderes Protokoll wählen/ }).click();
  await page.locator('[data-slot="item"]').filter({ has: page.locator('[data-protocol="Midazolam 1 mg/ml · NaCl 0,9 % · < 10 kg"]') })
    .getByRole("button", { name: "Diese Version verwenden" }).click();
  await expect(page.getByLabel("Dosis", { exact: true })).toHaveValue("0,1");
  await expect(page.locator('[data-current="true"]').getByTestId("rate")).toContainText("0,2 ml/h");
});
