import { setInterfaceLanguage } from "./helpers";
import { expect, type Page, test } from "@playwright/test";

/**
 * Worked example A through the real interface, once per language (spec Section 12):
 * 2.4 kg, 30 µg/ml, 0.02 µg/kg/min gives 0.096 ml/h; the setting 0.10 ml/h gives +4.17 %.
 */
type Labels = { weight: RegExp; find: RegExp; use: RegExp; dose: string; setting: string };
const DE: Labels = {
  weight: /^Gewicht$/,
  find: /Weiter/,
  use: /Diese Version verwenden/,
  dose: "Dosis",
  setting: "Pumpeneinstellung",
};
const EN: Labels = {
  weight: /^Weight$/,
  find: /Continue/,
  use: /Use this version/,
  dose: "Dose",
  setting: "Pump setting",
};

async function start(page: Page, language: "de" | "en") {
  await page.goto("/calculate");
  await setInterfaceLanguage(page, language === "de" ? "Deutsch" : "English");
}

/** The prepare panel calculates as soon as weight and dose are valid; there is no button. */
async function calculate(page: Page, labels: Labels, weight: string, dose: string) {
  await page.getByRole("radio", { name: "Adrenalin", exact: true }).click();
  await page.getByLabel(labels.weight).fill(weight);
  await page.getByRole("button", { name: labels.find }).click();
  await page.getByRole("button", { name: labels.use }).first().click();
  await page.getByLabel(labels.dose, { exact: true }).fill(dose);
}

test("example A in German: decimal comma, exact rate and deviation", async ({ page }) => {
  await start(page, "de");
  await calculate(page, DE, "2,4", "0,02");
  await expect(page.getByText("Adrenalin 30 µg/ml · G 5 % · < 10 kg").first()).toBeVisible();
  await expect(page.getByText("0,096 ml/h").first()).toBeVisible();
  await expect(page.getByText("48,5 ml")).toBeVisible();
  // The Perfusor Space profile warns only below 0,01 ml/h, so 0,096 ml/h shows no low-rate warning.
  await expect(page.getByText(/liegt unter/)).toHaveCount(0);
  // Secondary information is folded away until someone asks for it; the version is part of it.
  await expect(page.getByText("Pro Stunde statt pro Minute oder Tag")).toBeHidden();
  await expect(page.getByText(/Version \d/)).toBeHidden();

  await page.getByLabel(DE.setting).fill("0,10");
  await expect(page.locator("[data-current='true']").getByText("+4,17 %", { exact: true })).toBeVisible();

  await page.getByRole("button", { name: "Gegenkontrolle" }).click();
  await expect(page).toHaveURL(/cross-check/);
  await page.getByLabel("An der Pumpe abgelesene Laufrate").fill("0,1");
  await page.getByRole("button", { name: "Vergleichen" }).click();
  await expect(page.getByText("Stimmt mit der vorgesehenen Einstellung überein.")).toBeVisible();
});

test("example A in English: the same number with a decimal point", async ({ page }) => {
  await start(page, "en");
  await calculate(page, EN, "2.4", "0.02");
  await expect(page.getByText("0.096 ml/h").first()).toBeVisible();
  await page.getByLabel(EN.setting).fill("0.10");
  await expect(page.locator("[data-current='true']").getByText("+4.17 %", { exact: true })).toBeVisible();
});

test("a per-hour mistake is blocked and shows no rate", async ({ page }) => {
  await start(page, "en");
  await calculate(page, EN, "2.4", "20");
  await expect(page.getByText("No result: please check")).toBeVisible();
  await expect(page.getByText(/above the limit 2 µg\/kg\/min/)).toBeVisible();
  await expect(page.getByText("Calculated rate", { exact: true })).toHaveCount(0);
  // The dose stays editable on the same screen.
  await expect(page.getByLabel(EN.dose, { exact: true })).toHaveValue("20");
});

test("ambiguous input is refused before anything is sent", async ({ page }) => {
  await start(page, "en");
  await page.getByRole("radio", { name: "Adrenalin", exact: true }).click();
  await page.getByLabel(/^Weight$/).fill("2.400");
  await expect(page.getByText(/Ambiguous/)).toBeVisible();
  await expect(page.getByRole("button", { name: /Continue/ })).toBeDisabled();
});

test("a changed setting hides the old deviation, and a reload keeps no case (AT-05, AT-10)", async ({ page }) => {
  await start(page, "en");
  await calculate(page, EN, "2.4", "0.02");
  await page.getByLabel(EN.setting).fill("0.10");
  await expect(page.locator("[data-current='true']").getByText("+4.17 %", { exact: true })).toBeVisible();
  await page.getByLabel(EN.setting).fill("0.09");
  await expect(page.locator("[data-current='true']").getByText("+4.17 %", { exact: true })).toHaveCount(0);

  await page.goto("/cross-check");
  await expect(page.getByText(/There is no calculation in this window/)).toBeVisible();
});

test("check a running perfusor", async ({ page }) => {
  await page.goto("/check");
  await setInterfaceLanguage(page, "English");
  await page.getByRole("radio", { name: "Adrenalin", exact: true }).click();
  await page.getByLabel(/^Weight$/).fill("2.4");
  await page.getByRole("button", { name: /Continue/ }).click();
  await page.getByRole("button", { name: /Use this version/ }).first().click();
  // Approved adrenaline protocols differ in concentration, so the label must be copied.
  await page.getByLabel("Drug amount on the label").fill("1.5");
  await page.getByLabel("Final volume on the label").fill("50");
  await page.getByRole("button", { name: "Continue", exact: true }).click();
  await page.getByLabel("Rate on the pump").fill("0.10");
  await expect(page.getByTestId("delivered")).toContainText("0.0208333");
});

test("protocol office: change, four-eyes review, publication", async ({ page }) => {
  await page.goto("/office");
  await setInterfaceLanguage(page, "English");
  const signIn = async (user: string, password: string) => {
    await page.getByLabel("Username", { exact: true }).fill(user);
    await page.getByLabel("Password", { exact: true }).fill(password);
    await page.getByRole("button", { name: "Sign in" }).click();
  };
  await signIn("editor", "dev-editor-password");
  await page.getByRole("link", { name: /version 2/i }).first().click();
  await expect(page.getByRole("heading", { name: "Adrenalin 30 µg/ml · G 5 % · < 10 kg · version 2" })).toBeVisible();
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
  await setInterfaceLanguage(page, "English");
  await page.getByRole("button", { name: "Explain: Why the weight matters" }).click();
  await expect(page.getByText(/Protocols are written for weight ranges/)).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(page.getByText(/Protocols are written for weight ranges/)).toBeHidden();
  // Closing the hint does not step back or lose anything.
  await expect(page.getByRole("heading", { name: "Who is it for?" })).toBeVisible();
});

test("keyboard: Enter moves on, Esc steps back and keeps the input", async ({ page }) => {
  await page.goto("/calculate");
  await setInterfaceLanguage(page, "English");
  await page.getByRole("radio", { name: "Adrenalin", exact: true }).click();
  await page.getByLabel(/^Weight$/).fill("2.4");
  await page.getByLabel(/^Weight$/).press("Enter");
  await expect(page.getByRole("heading", { name: "Which protocol?" })).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(page.getByRole("heading", { name: "Who is it for?" })).toBeVisible();
  await expect(page.getByLabel(/^Weight$/)).toHaveValue("2.4");
});

test("login page remembers the username, never the password", async ({ page }) => {
  await page.goto("/office/users");
  await setInterfaceLanguage(page, "English");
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
  await setInterfaceLanguage(page, "English");
  await page.getByLabel("Username", { exact: true }).fill("editor2");
  await page.getByLabel("Password", { exact: true }).fill("dev-editor2-password");
  await page.getByRole("button", { name: "Sign in" }).click();
  await page.getByRole("button", { name: "New protocol" }).click();
  const dialog = page.getByRole("dialog");
  await dialog.getByRole("combobox", { name: "Medication" }).click();
  await page.getByRole("option", { name: "Adrenalin", exact: true }).click();
  await dialog.getByLabel("Addition to the name (optional)").fill("Adrenalin test protocol");
  await dialog.getByRole("button", { name: "Create draft" }).click();
  await expect(page.getByRole("heading", { name: /Adrenalin test protocol · version 1/ })).toBeVisible();
  await expect(page.getByText("Draft", { exact: true }).first()).toBeVisible();
  await expect(page.getByText(/of \d+ pass/)).toBeVisible();
});

test("Portuguese preview persists and decimal comma and dot send the same dose", async ({ page }) => {
  await page.goto("/calculate");
  await setInterfaceLanguage(page, "Português (prévia)");
  await page.reload();
  await expect(page.locator("html")).toHaveAttribute("lang", "pt-BR");
  await expect(page.getByText("Os protocolos são fornecidos por cada hospital.")).toBeVisible();
  await page.getByRole("radio", { name: "Midazolam", exact: true }).click();
  await page.getByLabel("Peso", { exact: true }).fill("2");
  await page.getByRole("button", { name: "Continuar" }).click();
  const protocol = page.locator("[data-slot=item]").filter({ has: page.locator('[data-protocol="Midazolam 1 mg/ml · NaCl 0,9 % · < 10 kg"]') });
  await protocol.getByRole("button", { name: "Usar esta versão" }).click();
  const values = [];
  const rates = [];
  for (const typed of ["0,5", "0.5"]) {
    const dose = page.getByLabel("Dose", { exact: true });
    await dose.fill("");
    const reply = page.waitForResponse("**/api/calculations");
    await dose.fill(typed);
    const response = await reply;
    values.push(response.request().postDataJSON().dose.value);
    rates.push((await response.json()).exact_rate.value);
  }
  expect(values).toEqual(["0.5", "0.5"]);
  expect(rates[0]).toEqual(rates[1]);
});
