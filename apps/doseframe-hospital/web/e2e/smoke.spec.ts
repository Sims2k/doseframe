import { expect, type Page, test } from "@playwright/test";

/**
 * Worked example A through the real interface, once per language (spec Section 12):
 * 2.4 kg, 30 µg/ml, 0.02 µg/kg/min gives 0.096 ml/h; the setting 0.10 ml/h gives +4.17 %.
 */
type Labels = { weight: RegExp; find: RegExp; use: RegExp; dose: string; run: string };
const DE: Labels = {
  weight: /^Gewicht$/,
  find: /Weiter/,
  use: /Diese Version verwenden/,
  dose: "Verordnete Dosis",
  run: "Berechnen",
};
const EN: Labels = {
  weight: /^Weight$/,
  find: /Continue/,
  use: /Use this version/,
  dose: "Prescribed dose",
  run: "Calculate",
};

async function start(page: Page, language: "de" | "en") {
  await page.goto("/calculate");
  await page.getByRole("radio", { name: language === "de" ? "Deutsch" : "English" }).click();
}

async function calculate(page: Page, labels: Labels, weight: string, dose: string) {
  await page.getByRole("radio", { name: "Adrenalin (fictitious)" }).click();
  await page.getByLabel(labels.weight).fill(weight);
  await page.getByRole("button", { name: labels.find }).click();
  await page.getByRole("button", { name: labels.use }).first().click();
  await page.getByLabel(labels.dose).fill(dose);
  await page.getByRole("button", { name: labels.run, exact: true }).click();
}

test("example A in German: decimal comma, exact rate and deviation", async ({ page }) => {
  await start(page, "de");
  await calculate(page, DE, "2,4", "0,02");
  await expect(page.getByText("Adrenalin < 10 kg · Version 1").first()).toBeVisible();
  await expect(page.getByText("0,096 ml/h").first()).toBeVisible();
  await expect(page.getByText("48,5 ml")).toBeVisible();
  // Numbers inside warnings follow the language too: never "0.096" next to "0,096".
  await expect(page.getByText(/Die Laufrate 0,096 ml\/h liegt unter 0,1 ml\/h/)).toBeVisible();
  // Secondary information is folded away until someone asks for it.
  await expect(page.getByText("Pro Stunde statt pro Minute oder Tag")).toBeHidden();

  await page.getByText("Pumpeneinstellung prüfen").click();
  await page.getByLabel("Zu prüfende Pumpeneinstellung").fill("0,10");
  await page.getByRole("button", { name: "Einstellung prüfen", exact: true }).click();
  await expect(page.getByText("+4,17 %")).toBeVisible();

  await page.getByRole("button", { name: "Gegenkontrolle öffnen" }).click();
  await expect(page).toHaveURL(/cross-check/);
  await page.getByLabel("An der Pumpe abgelesene Laufrate").fill("0,1");
  await page.getByRole("button", { name: "Vergleichen" }).click();
  await expect(page.getByText("Stimmt mit der Berechnung überein.")).toBeVisible();
});

test("example A in English: the same number with a decimal point", async ({ page }) => {
  await start(page, "en");
  await calculate(page, EN, "2.4", "0.02");
  await expect(page.getByText("0.096 ml/h").first()).toBeVisible();
  await page.getByText("Check a pump setting").click();
  await page.getByLabel("Pump setting to check").fill("0.10");
  await page.getByRole("button", { name: "Check setting", exact: true }).click();
  await expect(page.getByText("+4.17 %")).toBeVisible();
});

test("a per-hour mistake is blocked and shows no rate", async ({ page }) => {
  await start(page, "en");
  await calculate(page, EN, "2.4", "20");
  await expect(page.getByText("No result: please check")).toBeVisible();
  await expect(page.getByText(/above the limit 2 µg\/kg\/min/)).toBeVisible();
  await expect(page.getByText("Set the pump")).toHaveCount(0);
  await page.getByRole("button", { name: "Change the dose" }).click();
  await expect(page.getByLabel("Prescribed dose")).toBeVisible();
});

test("ambiguous input is refused before anything is sent", async ({ page }) => {
  await start(page, "en");
  await page.getByRole("radio", { name: "Adrenalin (fictitious)" }).click();
  await page.getByLabel(/^Weight$/).fill("2.400");
  await expect(page.getByText(/Ambiguous/)).toBeVisible();
  await expect(page.getByRole("button", { name: /Continue/ })).toBeDisabled();
});

test("a changed setting hides the old deviation, and a reload keeps no case (AT-05, AT-10)", async ({ page }) => {
  await start(page, "en");
  await calculate(page, EN, "2.4", "0.02");
  await page.getByText("Check a pump setting").click();
  await page.getByLabel("Pump setting to check").fill("0.10");
  await page.getByRole("button", { name: "Check setting", exact: true }).click();
  await expect(page.getByText("+4.17 %")).toBeVisible();
  await page.getByLabel("Pump setting to check").fill("0.09");
  await expect(page.getByText("+4.17 %")).toHaveCount(0);

  await page.goto("/cross-check");
  await expect(page.getByText(/There is no calculation in this window/)).toBeVisible();
});

test("check a running perfusor", async ({ page }) => {
  await page.goto("/check");
  await page.getByRole("radio", { name: "English" }).click();
  await page.getByRole("radio", { name: "Adrenalin (fictitious)" }).click();
  await page.getByLabel(/^Weight$/).fill("2.4");
  await page.getByRole("button", { name: /Continue/ }).click();
  await page.getByRole("button", { name: /Use this version/ }).first().click();
  await page.getByLabel("Rate on the pump").fill("0.10");
  await page.getByRole("button", { name: "Calculate delivered dose" }).click();
  await expect(page.getByText("0.0208333 µg/kg/min").first()).toBeVisible();
});

test("protocol office: change, four-eyes review, publication", async ({ page }) => {
  await page.goto("/office");
  await page.getByRole("radio", { name: "English" }).click();
  const signIn = async (user: string, password: string) => {
    await page.getByLabel("Username", { exact: true }).fill(user);
    await page.getByLabel("Password", { exact: true }).fill(password);
    await page.getByRole("button", { name: "Sign in" }).click();
  };
  await signIn("editor", "dev-editor-password");
  await page.getByRole("link", { name: /v2/ }).first().click();
  await expect(page.getByRole("heading", { name: /Adrenalin < 10 kg · version 2/ })).toBeVisible();
  await page.getByRole("button", { name: "Submit for review" }).click();
  await expect(page.getByText("Submitted for review.")).toBeVisible();
  await page.getByRole("button", { name: /Account menu/ }).click();
  await page.getByRole("menuitem", { name: "Sign out" }).click();

  // Signing in again keeps the page: the approver now reviews the same version.
  await signIn("approver", "dev-approver-password");
  await expect(page.getByText("You did not write this change")).toBeVisible();
  await page.getByRole("button", { name: "Approve", exact: true }).click();
  await expect(page.getByText("Approved.")).toBeVisible();
  await expect(page.getByText("Published").first()).toBeVisible();
});

test("a hint explains a concept on tap", async ({ page }) => {
  await page.goto("/calculate");
  await page.getByRole("radio", { name: "English" }).click();
  await page.getByRole("button", { name: "Explain: Why the weight matters" }).click();
  await expect(page.getByText(/Protocols are written for weight ranges/)).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(page.getByText(/Protocols are written for weight ranges/)).toBeHidden();
  // Closing the hint does not step back or lose anything.
  await expect(page.getByRole("heading", { name: "Who is it for?" })).toBeVisible();
});

test("keyboard: Enter moves on, Esc steps back and keeps the input", async ({ page }) => {
  await page.goto("/calculate");
  await page.getByRole("radio", { name: "English" }).click();
  await page.getByRole("radio", { name: "Adrenalin (fictitious)" }).click();
  await page.getByLabel(/^Weight$/).fill("2.4");
  await page.getByLabel(/^Weight$/).press("Enter");
  await expect(page.getByRole("heading", { name: "Which protocol?" })).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(page.getByRole("heading", { name: "Who is it for?" })).toBeVisible();
  await expect(page.getByLabel(/^Weight$/)).toHaveValue("2.4");
});

test("login page remembers the username, never the password", async ({ page }) => {
  await page.goto("/office/users");
  await page.getByRole("radio", { name: "English" }).click();
  await expect(page).toHaveURL(/\/login\?next=%2Foffice%2Fusers/);
  await page.getByLabel("Username", { exact: true }).fill("admin");
  await page.getByLabel("Password", { exact: true }).fill("dev-admin-password");
  await page.getByRole("button", { name: "Show password" }).click();
  await expect(page.getByLabel("Password", { exact: true })).toHaveAttribute("type", "text");
  await page.getByRole("checkbox", { name: /Remember my username/ }).check();
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByRole("heading", { name: "Accounts" })).toBeVisible();

  await page.getByRole("button", { name: /Account menu/ }).click();
  await page.getByRole("menuitem", { name: "Sign out" }).click();
  await expect(page.getByLabel("Username", { exact: true })).toHaveValue("admin");
  await expect(page.getByLabel("Password", { exact: true })).toHaveValue("");
});

test("protocol office: a new protocol starts as a draft copied from a template", async ({ page }) => {
  await page.goto("/login?next=/office");
  await page.getByRole("radio", { name: "English" }).click();
  await page.getByLabel("Username", { exact: true }).fill("editor2");
  await page.getByLabel("Password", { exact: true }).fill("dev-editor2-password");
  await page.getByRole("button", { name: "Sign in" }).click();
  await page.getByRole("button", { name: "New protocol" }).click();
  const dialog = page.getByRole("dialog");
  await dialog.getByRole("combobox", { name: "Medication" }).click();
  await page.getByRole("option", { name: "Adrenalin (fictitious)" }).click();
  await dialog.getByLabel("Protocol name").fill("Adrenalin test protocol");
  await dialog.getByRole("button", { name: "Create draft" }).click();
  await expect(page.getByRole("heading", { name: /Adrenalin test protocol · version 1/ })).toBeVisible();
  await expect(page.getByText("Draft", { exact: true }).first()).toBeVisible();
  await expect(page.getByText(/of \d+ pass/)).toBeVisible();
});
