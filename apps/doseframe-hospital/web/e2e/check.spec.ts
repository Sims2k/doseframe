import { expect, test } from "@playwright/test";
import { startCheck } from "./helpers";

/** The check panel for a running perfusor (V2-04, V2-05, V2-08, V2-20). */

test("check panel: label locked, estimate, weight change, no preparation (AT-19, AT-28)", async ({ page }) => {
  await startCheck(page, { weight: "2,4", protocol: "Adrenalin 30 µg/ml · G 5 % · < 10 kg", rate: "0,10", labelAmount: "1,5", labelVolume: "50" });
  await expect(page.getByRole("heading", { name: "Laufenden Perfusor prüfen" })).toBeVisible();
  await expect(page.getByTestId("label-locked")).toContainText("1,5 mg / 50 ml");
  await page.getByLabel("läuft seit").fill("2");
  await expect(page.getByTestId("infused")).toHaveText("ca. 0,2 ml (bei gleichbleibender Rate)");
  const before = await page.getByTestId("delivered").textContent();
  await page.getByLabel("Gewicht").fill("4,8");
  await expect(page.getByTestId("delivered")).not.toHaveText(before ?? "");
  await expect(page.getByTestId("label-locked")).toContainText("1,5 mg / 50 ml");
  await expect(page.getByTestId("preparation")).toHaveCount(0);
});

test("check panel in English: label locked, estimate, previous result while pending", async ({ page }) => {
  await startCheck(page, { weight: "2.4", protocol: "Adrenalin 30 µg/ml · G 5 % · < 10 kg", rate: "0.10", labelAmount: "1.5", labelVolume: "50", runningFor: "2", language: "en" });
  await expect(page.getByTestId("label-locked")).toContainText("1.5 mg / 50 ml");
  await expect(page.getByTestId("infused")).toHaveText("approx. 0.2 ml (at constant rate)");
  await expect(page.getByTestId("preparation")).toHaveCount(0);
  await expect(page.getByText(/version \d/i)).toBeHidden();
  let release = () => {};
  const held = new Promise<void>((resolve) => {
    release = resolve;
  });
  await page.route("**/api/reverse-checks", async (route) => {
    await held;
    await route.continue();
  });
  try {
    await page.getByLabel("Rate on the pump").fill("0.192");
    await expect(page.getByRole("group", { name: "previous result" })).toBeVisible();
    await expect(page.locator("[data-current='true']")).toHaveCount(0);
    await expect(page.getByRole("button", { name: "Copy" })).toBeDisabled();
    await page.emulateMedia({ media: "print" });
    await expect(page.getByText("No current result")).toBeVisible();
    await page.emulateMedia({ media: "screen" });
  } finally {
    release();
  }
  await expect(page.locator("[data-current='true']").getByTestId("delivered")).toBeVisible();
  await expect(page.locator("[data-current='false']")).toHaveCount(0);
});

test("prescribed-dose comparison still works", async ({ page }) => {
  await startCheck(page, { weight: "2,4", protocol: "Adrenalin 30 µg/ml · G 5 % · < 10 kg", rate: "0,096", prescribed: "0,02", labelAmount: "1,5", labelVolume: "50" });
  await expect(page.getByTestId("deviation")).toHaveText(/0 %/);
});

test("the previous result while the next is calculated is muted, not exported and not printed (AT-30)", async ({ page }) => {
  await startCheck(page, { weight: "2,4", protocol: "Adrenalin 30 µg/ml · G 5 % · < 10 kg", rate: "0,096", labelAmount: "1,5", labelVolume: "50" });
  await expect(page.getByTestId("delivered")).toContainText("0,02");
  // Hold the next request so the earlier result stays on screen while it is pending.
  let release = () => {};
  const held = new Promise<void>((resolve) => {
    release = resolve;
  });
  await page.route("**/api/reverse-checks", async (route) => {
    await held;
    await route.continue();
  });
  try {
    await page.getByLabel("Laufrate an der Pumpe").fill("0,192");
    const previous = page.getByRole("group", { name: "vorheriges Ergebnis" });
    await expect(previous).toBeVisible();
    await expect(previous.getByTestId("delivered")).toContainText("0,02");
    await expect(page.locator("[data-current='true']")).toHaveCount(0);
    await expect(page.getByRole("button", { name: "Kopieren" })).toBeDisabled();
    await expect(page.getByRole("button", { name: "Drucken" })).toBeDisabled();
    await page.emulateMedia({ media: "print" });
    await expect(page.locator("[data-current='false']")).toBeHidden();
    await expect(page.getByText("Kein aktuelles Ergebnis")).toBeVisible();
    await page.emulateMedia({ media: "screen" });
  } finally {
    release();
  }
  await expect(page.locator("[data-current='true']").getByTestId("delivered")).toContainText("0,04");
  await expect(page.locator("[data-current='false']")).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Kopieren" })).toBeEnabled();
});

test("an unreadable optional field leaves no current result (AT-30)", async ({ page }) => {
  await startCheck(page, { weight: "2,4", protocol: "Adrenalin 30 µg/ml · G 5 % · < 10 kg", rate: "0,096", labelAmount: "1,5", labelVolume: "50" });
  await expect(page.getByTestId("delivered")).toBeVisible();
  await page.getByLabel("Verordnete Dosis").fill("0,0x");
  await expect(page.getByTestId("delivered")).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Kopieren" })).toBeDisabled();
  await expect(page.getByRole("button", { name: "Drucken" })).toBeDisabled();
  await page.emulateMedia({ media: "print" });
  await expect(page.getByText("Kein aktuelles Ergebnis")).toBeVisible();
  await page.emulateMedia({ media: "screen" });
  await page.getByLabel("Verordnete Dosis").fill("");
  await page.getByLabel("läuft seit").fill("2x");
  await expect(page.getByTestId("delivered")).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Kopieren" })).toBeDisabled();
});

test("an unreadable label value blocks the label step; the label is shown again on return", async ({ page }) => {
  await startCheck(page, { weight: "2,4", protocol: "Adrenalin 30 µg/ml · G 5 % · < 10 kg", rate: "0,096", labelAmount: "1,5", labelVolume: "50" });
  await page.getByTestId("label-locked").getByRole("button").click();
  await expect(page.getByLabel("Wirkstoffmenge laut Etikett")).toHaveValue("1,5");
  await expect(page.getByLabel("Endvolumen laut Etikett")).toHaveValue("50");
  await page.getByLabel("Endvolumen laut Etikett").fill("5x");
  await expect(page.getByRole("button", { name: "Weiter", exact: true })).toBeDisabled();
});

test("a blocked check shows no numbers (AT-30)", async ({ page }) => {
  await startCheck(page, { weight: "2,4", protocol: "Adrenalin 30 µg/ml · G 5 % · < 10 kg", rate: "0,096", labelAmount: "1,5", labelVolume: "50" });
  await expect(page.getByTestId("delivered")).toBeVisible();
  // A weight outside the protocol's range is blocked by the server.
  await page.getByLabel("Gewicht").fill("50");
  await expect(page.getByTestId("findings")).toBeVisible();
  await expect(page.getByTestId("delivered")).toHaveCount(0);
  await expect(page.locator("[data-current]")).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Kopieren" })).toBeDisabled();
});

test("a label amount keeps its entered unit through edit, request and export", async ({ page, context }) => {
  await context.grantPermissions(["clipboard-read", "clipboard-write"]);
  await startCheck(page, { weight: "2.4", protocol: "Adrenalin 30 µg/ml · G 5 % · < 10 kg", labelAmount: "30000", labelVolume: "50", language: "en" });
  await page.getByTestId("label-locked").getByRole("button").click();
  await page.getByRole("button", { name: "Unit: mg" }).click();
  await page.getByRole("menuitemradio", { name: "µg", exact: true }).click();
  await expect(page.getByLabel("Drug amount on the label")).toHaveValue("30000");
  await expect(page.getByTestId("conversion")).toContainText("30 mg");
  await page.getByRole("button", { name: "Continue", exact: true }).click();
  await expect(page.getByTestId("label-locked")).toContainText("30000 µg / 50 ml");
  await page.getByTestId("label-locked").getByRole("button").click();
  await expect(page.getByRole("button", { name: "Unit: µg" })).toBeVisible();
  await expect(page.getByLabel("Drug amount on the label")).toHaveValue("30000");
  await page.getByRole("button", { name: "Continue", exact: true }).click();
  const request = page.waitForRequest("**/api/reverse-checks");
  await page.getByLabel("Rate on the pump").fill("0.01");
  expect((await request).postDataJSON().label_drug_amount).toEqual({ value: "30000", unit: "µg" });
  await page.getByRole("button", { name: "Copy" }).click();
  expect(await page.evaluate(() => navigator.clipboard.readText())).toContain("30000 µg / 50 ml");
  await page.emulateMedia({ media: "print" });
  await expect(page.getByTestId("label-locked")).toContainText("30000 µg / 50 ml");
});

test("reverse derivation displays time conversion before drug amount", async ({ page }) => {
  await startCheck(page, { weight: "2.4", protocol: "Adrenalin 30 µg/ml · G 5 % · < 10 kg", rate: "0.1", labelAmount: "1.5", labelVolume: "50", language: "en" });
  await page.getByText("Details", { exact: true }).click();
  const time = page.getByRole("listitem").filter({ hasText: "Convert the time unit" });
  const amount = page.getByRole("listitem").filter({ hasText: "Convert the drug amount unit" });
  await expect(time).toContainText("0.0000208333 mg/kg/min");
  await expect(amount).toContainText("0.0208333 µg/kg/min");
});

test("a drug with different approved strengths requires the syringe label", async ({ page }) => {
  await page.goto("/check");
  await page.getByRole("radio", { name: "Midazolam", exact: true }).click();
  await page.getByLabel("Gewicht", { exact: true }).fill("2");
  await page.getByRole("button", { name: /Weiter/ }).click();
  await page.locator("[data-slot=item]").filter({ has: page.locator('[data-protocol="Midazolam 2 mg/ml · NaCl 0,9 % · < 10 kg"]') })
    .getByRole("button", { name: "Diese Version verwenden" }).click();
  const next = page.getByRole("button", { name: "Weiter", exact: true });
  await expect(next).toBeDisabled();
  await page.getByLabel("Wirkstoffmenge laut Etikett").fill("100");
  await expect(next).toBeDisabled();
  await page.getByLabel("Endvolumen laut Etikett").fill("50");
  await expect(next).toBeEnabled();
});
