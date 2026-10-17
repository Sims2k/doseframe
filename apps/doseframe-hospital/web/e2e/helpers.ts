import { type APIRequestContext, expect, type Page } from "@playwright/test";

/** The seeded development approver (fictitious.json); e2e runs on a fresh seeded database. */
const APPROVER = { username: "approver", password: "dev-approver-password" };

/** Select the medication, enter the weight in kg and confirm the named protocol (German interface). */
async function chooseProtocol(page: Page, path: string, medication: string, weight: string, protocol: string) {
  await page.goto(path);
  await page.getByRole("radio", { name: "Deutsch" }).click();
  await page.getByRole("radio", { name: medication }).click();
  await page.getByLabel(/^Gewicht$/).fill(weight);
  await page.getByRole("button", { name: /Weiter/ }).click();
  await page
    .locator("[data-slot=item]")
    .filter({ has: page.getByText(protocol, { exact: true }) })
    .getByRole("button", { name: "Diese Version verwenden" })
    .click();
}

/** Open the prepare panel for a protocol; with `dose`, enter it in the protocol's unit. */
export async function startCalculation(
  page: Page,
  {
    medication = "Adrenalin (fictitious)",
    weight,
    protocol,
    dose,
  }: { medication?: string; weight: string; protocol: string; dose?: string },
) {
  await chooseProtocol(page, "/calculate", medication, weight, protocol);
  await expect(page.getByRole("heading", { name: "Neuen Perfusor vorbereiten" })).toBeVisible();
  if (dose !== undefined) await page.getByLabel("Dosis").fill(dose);
}

/**
 * Open the check flow for a protocol and fill the label step and the panel. Values left out stay
 * empty: without label values the protocol concentration applies.
 */
export async function startCheck(
  page: Page,
  {
    medication = "Adrenalin (fictitious)",
    weight,
    protocol,
    rate,
    labelAmount,
    labelVolume,
    prescribed,
    runningFor,
  }: {
    medication?: string;
    weight: string;
    protocol: string;
    rate?: string;
    labelAmount?: string;
    labelVolume?: string;
    prescribed?: string;
    runningFor?: string;
  },
) {
  await chooseProtocol(page, "/check", medication, weight, protocol);
  if (labelAmount !== undefined) await page.getByLabel("Wirkstoffmenge laut Etikett").fill(labelAmount);
  if (labelVolume !== undefined) await page.getByLabel("Endvolumen laut Etikett").fill(labelVolume);
  await page.getByRole("button", { name: "Weiter", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Laufenden Perfusor prüfen" })).toBeVisible();
  if (rate !== undefined) await page.getByLabel("Laufrate an der Pumpe").fill(rate);
  if (runningFor !== undefined) await page.getByLabel("läuft seit").fill(runningFor);
  if (prescribed !== undefined) await page.getByLabel("Verordnete Dosis").fill(prescribed);
}

/** Withdraw the published version of a protocol through the API, signed in as the approver. */
export async function withdrawVersion(request: APIRequestContext, protocolName: string) {
  expect((await request.post("/api/auth/login", { data: APPROVER })).ok()).toBe(true);
  const protocols: {
    protocol: { name: string };
    versions: { version_id: string; state: string }[];
  }[] = await (await request.get("/api/protocols")).json();
  const published = protocols
    .find((p) => p.protocol.name === protocolName)
    ?.versions.find((v) => v.state === "published");
  if (!published) throw new Error(`no published version of ${protocolName}`);
  const withdrawn = await request.post(`/api/versions/${published.version_id}/withdraw`, {
    data: { reason: "e2e: withdrawn between two requests", fallback_note: "Papiertabelle (fictitious)" },
  });
  expect(withdrawn.ok()).toBe(true);
}
