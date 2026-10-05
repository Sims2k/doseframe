import { expect, type Page, test } from "@playwright/test";

/**
 * Worked example A through the real interface, once per language (spec Section 12):
 * 2.4 kg, 30 µg/ml, 0.02 µg/kg/min gives 0.096 ml/h; the setting 0.10 ml/h gives +4.17 %.
 */
async function chooseLanguage(page: Page, language: "de" | "en") {
  await page.getByRole("button", { name: language, exact: true }).click();
}

async function pickAdrenaline(page: Page, weight: string, labels: { medication: RegExp; weight: RegExp; find: RegExp; use: RegExp }) {
  await page.getByLabel(labels.medication).selectOption({ label: "Adrenalin (fictitious)" });
  await page.getByLabel(labels.weight).fill(weight);
  await page.getByRole("button", { name: labels.find }).click();
  await page.getByRole("button", { name: labels.use }).first().click();
}

test("example A in German: decimal comma, exact rate and deviation", async ({ page }) => {
  await page.goto("/calculate");
  await chooseLanguage(page, "de");
  await pickAdrenaline(page, "2,4", {
    medication: /Medikament/,
    weight: /^Gewicht$/,
    find: /Protokolle anzeigen/,
    use: /Diese Version verwenden/,
  });
  await expect(page.getByText("Adrenalin < 10 kg · Version 1").first()).toBeVisible();
  await page.getByLabel("Verordnete Dosis").fill("0,02");
  await expect(page.getByText("0,02 µg/kg/min")).toBeVisible(); // read-back
  await page.getByLabel("Zu prüfende Pumpeneinstellung").fill("0,10");
  await page.getByRole("button", { name: "Berechnen" }).click();
  await expect(page.getByText("0,096 ml/h").first()).toBeVisible();
  await expect(page.getByText("+4,17 %")).toBeVisible();
  await expect(page.getByText("48,5 ml")).toBeVisible();
  // Numbers inside warnings follow the language too: never "0.096" next to "0,096".
  await expect(page.getByText(/Die Laufrate 0,096 ml\/h liegt unter 0,1 ml\/h/)).toBeVisible();

  await page.getByRole("button", { name: "Gegenkontrolle öffnen" }).click();
  await expect(page).toHaveURL(/cross-check/);
  await page.getByLabel("An der Pumpe abgelesene Laufrate").fill("0,1");
  await page.getByRole("button", { name: "Vergleichen" }).click();
  await expect(page.getByText("Stimmt mit der Berechnung überein.")).toBeVisible();
});

test("example A in English: the same number with a decimal point", async ({ page }) => {
  await page.goto("/calculate");
  await chooseLanguage(page, "en");
  await pickAdrenaline(page, "2.4", {
    medication: /Medication/,
    weight: /^Weight$/,
    find: /Show protocols/,
    use: /Use this version/,
  });
  await page.getByLabel("Prescribed dose").fill("0.02");
  await page.getByLabel("Pump setting to check").fill("0.10");
  await page.getByRole("button", { name: "Calculate" }).click();
  await expect(page.getByText("0.096 ml/h").first()).toBeVisible();
  await expect(page.getByText("+4.17 %")).toBeVisible();
});

test("a per-hour mistake is blocked and shows no rate", async ({ page }) => {
  await page.goto("/calculate");
  await chooseLanguage(page, "en");
  await pickAdrenaline(page, "2.4", {
    medication: /Medication/,
    weight: /^Weight$/,
    find: /Show protocols/,
    use: /Use this version/,
  });
  await page.getByLabel("Prescribed dose").fill("20");
  await page.getByRole("button", { name: "Calculate" }).click();
  await expect(page.getByText("No result: please check")).toBeVisible();
  await expect(page.getByText(/above the limit 2 µg\/kg\/min/)).toBeVisible();
  await expect(page.getByText("Exact rate")).toHaveCount(0);
  await expect(page.getByText("Dose at this setting")).toHaveCount(0);
});

test("ambiguous input is refused before anything is sent", async ({ page }) => {
  await page.goto("/calculate");
  await chooseLanguage(page, "en");
  await page.getByLabel(/^Weight$/).fill("2.400");
  await expect(page.getByText(/Ambiguous/)).toBeVisible();
  await expect(page.getByRole("button", { name: /Show protocols/ })).toBeDisabled();
});

test("protocol office: change, four-eyes review, publication", async ({ page }) => {
  await page.goto("/office");
  await chooseLanguage(page, "en");
  const signIn = async (user: string, password: string) => {
    await page.getByLabel("Username").fill(user);
    await page.getByLabel("Password").fill(password);
    await page.getByRole("button", { name: "Sign in" }).click();
  };
  await signIn("editor", "dev-editor-password");
  await page.getByRole("link", { name: /v2/ }).first().click();
  await expect(page.getByRole("heading", { name: /Adrenalin < 10 kg · version 2/ })).toBeVisible();
  await page.getByRole("button", { name: "Submit for review" }).click();
  await expect(page.getByText("Submitted for review.")).toBeVisible();
  await page.getByRole("button", { name: "Sign out" }).click();

  // Signing in again keeps the page: the approver now reviews the same version.
  await signIn("approver", "dev-approver-password");
  await expect(page.getByText("You did not write this change")).toBeVisible();
  await page.getByRole("button", { name: "Approve" }).click();
  await expect(page.getByText("Approved.")).toBeVisible();
  await expect(page.getByText("Published").first()).toBeVisible();
});

test("a changed input clears the result, and a reload keeps no case (AT-05, AT-10)", async ({ page }) => {
  await page.goto("/calculate");
  await chooseLanguage(page, "en");
  await pickAdrenaline(page, "2.4", {
    medication: /Medication/,
    weight: /^Weight$/,
    find: /Show protocols/,
    use: /Use this version/,
  });
  await page.getByLabel("Prescribed dose").fill("0.02");
  await page.getByRole("button", { name: "Calculate" }).click();
  await expect(page.getByText("0.096 ml/h").first()).toBeVisible();
  await page.getByLabel("Prescribed dose").fill("0.03");
  await expect(page.getByText("Exact rate")).toHaveCount(0);

  await page.getByRole("button", { name: "Calculate" }).click();
  await expect(page.getByText("Exact rate")).toBeVisible();
  await page.goto("/cross-check");
  await expect(page.getByText(/There is no calculation in this window/)).toBeVisible();
});
