import { setInterfaceLanguage } from "./helpers";
import { expect, type Page, test } from "@playwright/test";

/** Single-dose fields in the protocol office, in German (the default) and once in English, through the real interface. */

async function draftFromAmpicillin(page: Page, name: string) {
  await page.goto("/login?next=/office");
  await page.getByLabel("Benutzername", { exact: true }).fill("editor2");
  await page.getByLabel("Passwort", { exact: true }).fill("dev-editor2-password");
  await page.getByRole("button", { name: "Anmelden" }).click();
  await page.getByRole("button", { name: "Neues Protokoll" }).click();
  const dialog = page.getByRole("dialog");
  await dialog.getByRole("combobox", { name: "Medikament" }).click();
  await page.getByRole("option", { name: "Ampicillin", exact: true }).click();
  await dialog.getByLabel("Zusatz zum Namen (optional)").fill(name);
  await dialog.getByRole("combobox", { name: "Ausgehend von" }).click();
  await page.getByRole("option", { name: /^Ampicillin 100 mg\/ml · 2-ml-Spritze · < 10 kg · Version \d+$/ }).click();
  await dialog.getByRole("button", { name: "Entwurf anlegen" }).click();
  await expect(page.getByRole("heading", { name: new RegExp(name) })).toBeVisible();
}

test("single-dose fields: show, flag a missing deviation, save and reload", async ({ page }) => {
  await draftFromAmpicillin(page, "Ampicillin office fields");

  await expect(page.getByText("Übliche Einheiten", { exact: true })).toBeVisible();
  await expect(page.getByText("Maximale Rundungsabweichung (%)", { exact: true })).toBeVisible();
  await expect(page.getByText("Gaben pro Tag", { exact: true })).toBeVisible();
  const rounding = page.getByLabel("Rundungsregel");
  await expect(rounding).toHaveText("Benachbarte Spritzenschritte anbieten");
  await rounding.click();
  await page.getByRole("option", { name: "Nächster Schritt (ohne Mindestschritt)", exact: true }).click();
  await expect(rounding).toHaveText("Nächster Schritt (ohne Mindestschritt)");
  await rounding.click();
  await page.getByRole("option", { name: "Benachbarte Spritzenschritte anbieten", exact: true }).click();
  await expect(page.getByText("Tagesdosis → Einzelgabe")).toBeVisible();
  await expect(page.getByText("Erwartetes Volumen", { exact: true })).toBeVisible();

  const deviation = page.getByLabel("Maximale Rundungsabweichung (%)");
  const submit = page.getByRole("button", { name: "Zur Prüfung einreichen" });
  await deviation.fill("");
  await expect(page.getByText(/keine größte Rundungsabweichung/)).toBeVisible();
  await expect(submit).toBeDisabled();

  await deviation.fill("12");
  // Four doses a day change the reference case: 100 mg/kg/d at 3.2 kg is 80 mg, 0.8 ml.
  await page.getByLabel("Gaben pro Tag").fill("4");
  await page.getByLabel("Erwartetes Ergebnis: Wert").fill("80");
  await page.getByLabel("Erwartetes Volumen: Wert").fill("0.8");
  await page.getByLabel("Übliche Einheiten 1").click();
  await page.getByRole("option", { name: "mg/kg/h", exact: true }).click();
  await expect(page.getByText(/keine größte Rundungsabweichung/)).toBeHidden();
  await expect(submit).toBeEnabled();

  await page.getByLabel("Grund der Änderung").fill("Einzeldosis-Felder geprüft");
  await page.getByRole("button", { name: "Entwurf speichern" }).first().click();
  await expect(page.getByText("Entwurf gespeichert.")).toBeVisible();

  await page.reload();
  await expect(page.getByLabel("Maximale Rundungsabweichung (%)")).toHaveValue("12");
  await expect(page.getByLabel("Gaben pro Tag")).toHaveValue("4");
  await expect(page.getByLabel("Übliche Einheiten 1")).toHaveText("mg/kg/h");
  await expect(page.getByLabel("Rundungsregel")).toHaveText("Benachbarte Spritzenschritte anbieten");
  await expect(page.getByText("Tagesdosis → Einzelgabe")).toBeVisible();
  await expect(page.getByLabel("Erwartetes Volumen: Wert")).toHaveValue("0.8");
});

test("usual-unit options follow the dose unit of the draft", async ({ page }) => {
  await draftFromAmpicillin(page, "Ampicillin unit options");

  await page.getByLabel("Übliche Einheiten 1").click();
  await expect(page.getByRole("option", { name: "mg/kg/h", exact: true })).toBeVisible();
  await expect(page.getByRole("option", { name: "mg/kg/d", exact: true })).toHaveCount(0);
  await page.keyboard.press("Escape");

  await page.getByLabel("Dosiseinheit").fill("mg/kg/h");
  await page.getByLabel("Übliche Einheiten 1").click();
  await expect(page.getByRole("option", { name: "mg/kg/d", exact: true })).toBeVisible();
  await expect(page.getByRole("option", { name: "mg/kg/h", exact: true })).toHaveCount(0);
});

test("single-dose fields in English: labels, missing deviation, save and reload", async ({ page }) => {
  await page.goto("/login?next=/office");
  await setInterfaceLanguage(page, "English");
  await page.getByLabel("Username", { exact: true }).fill("editor2");
  await page.getByLabel("Password", { exact: true }).fill("dev-editor2-password");
  await page.getByRole("button", { name: "Sign in" }).click();
  await page.getByRole("button", { name: "New protocol" }).click();
  const dialog = page.getByRole("dialog");
  await dialog.getByRole("combobox", { name: "Medication" }).click();
  await page.getByRole("option", { name: "Ampicillin", exact: true }).click();
  await dialog.getByLabel("Addition to the name (optional)").fill("Ampicillin office fields en");
  await dialog.getByRole("combobox", { name: "Start from" }).click();
  await page.getByRole("option", { name: /^Ampicillin 100 mg\/ml · 2 ml syringe · < 10 kg · version \d+$/ }).click();
  await dialog.getByRole("button", { name: "Create draft" }).click();
  await expect(page.getByRole("heading", { name: /Ampicillin office fields en/ })).toBeVisible();

  await expect(page.getByText("Usual units", { exact: true })).toBeVisible();
  await expect(page.getByText("Maximum rounding deviation (%)", { exact: true })).toBeVisible();
  await expect(page.getByText("Doses per day", { exact: true })).toBeVisible();
  await expect(page.getByText("Daily dose → single dose")).toBeVisible();

  const deviation = page.getByLabel("Maximum rounding deviation (%)");
  const submit = page.getByRole("button", { name: "Submit for review" });
  await deviation.fill("");
  await expect(page.getByText(/names no maximum rounding deviation/)).toBeVisible();
  await expect(submit).toBeDisabled();

  await deviation.fill("12");
  await page.getByLabel("Doses per day").fill("4");
  await page.getByLabel("Expected result: value").fill("80");
  await page.getByLabel("Expected volume: value").fill("0.8");
  await expect(page.getByText(/names no maximum rounding deviation/)).toBeHidden();
  await expect(submit).toBeEnabled();

  await page.getByLabel("Reason for the change").fill("Single-dose fields checked");
  await page.getByRole("button", { name: "Save draft" }).first().click();
  await expect(page.getByText("Draft saved.")).toBeVisible();

  await page.reload();
  await expect(page.getByLabel("Maximum rounding deviation (%)")).toHaveValue("12");
  await expect(page.getByLabel("Doses per day")).toHaveValue("4");
});
