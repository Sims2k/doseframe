import { type APIRequestContext, expect, type Page } from "@playwright/test";

/** The seeded development approver (fictitious.json); e2e runs on a fresh seeded database. */
const APPROVER = { username: "approver", password: "dev-approver-password" };

export type Language = "de" | "en";

export async function setInterfaceLanguage(page: Page, label: string) {
  await page.getByTestId("language-menu").click();
  await page.getByRole("menuitemradio", { name: label, exact: true }).click();
}

/** The interface words the helpers click and fill, per language. */
const WORDS = {
  de: {
    switch: "Deutsch",
    weight: /^Gewicht$/,
    next: /Weiter/,
    use: "Diese Version verwenden",
    prepare: "Neuen Perfusor vorbereiten",
    singleDose: "Einzeldosis (aufgeteilte Tagesdosis)",
    dose: "Dosis",
    labelAmount: "Wirkstoffmenge laut Etikett",
    labelVolume: "Endvolumen laut Etikett",
    labelNext: "Weiter",
    check: "Laufenden Perfusor prüfen",
    rate: "Laufrate an der Pumpe",
    runningFor: "läuft seit",
    prescribed: "Verordnete Dosis",
  },
  en: {
    switch: "English",
    weight: /^Weight$/,
    next: /Continue/,
    use: "Use this version",
    prepare: "Prepare a new perfusor",
    singleDose: "Single dose (divided daily dose)",
    dose: "Dose",
    labelAmount: "Drug amount on the label",
    labelVolume: "Final volume on the label",
    labelNext: "Continue",
    check: "Check a running perfusor",
    rate: "Rate on the pump",
    runningFor: "running for",
    prescribed: "Prescribed dose",
  },
} as const;

/** Select the medication, enter the weight in kg and confirm the named protocol. */
async function chooseProtocol(
  page: Page,
  path: string,
  medication: string,
  weight: string,
  protocol: string,
  language: Language,
) {
  const w = WORDS[language];
  await page.goto(path);
  await setInterfaceLanguage(page, w.switch);
  await page.getByRole("radio", { name: medication, exact: true }).click();
  await page.getByLabel(w.weight).fill(weight);
  await page.getByRole("button", { name: w.next }).click();
  await page
    .locator("[data-slot=item]")
    // the canonical name, or a protocol whose name ends in this addition (V3-12)
    .filter({ has: page.locator(`[data-protocol="${protocol}"], [data-protocol$=" · ${protocol}"]`) })
    .getByRole("button", { name: w.use })
    .click();
}

/** Open the prepare panel (or the divided-dose panel) for a protocol; with `dose`, enter it in the protocol's unit. */
export async function startCalculation(
  page: Page,
  {
    medication = "Adrenalin",
    weight,
    protocol,
    dose,
    language = "de",
  }: { medication?: string; weight: string; protocol: string; dose?: string; language?: Language },
) {
  const w = WORDS[language];
  await chooseProtocol(page, "/calculate", medication, weight, protocol, language);
  await expect(
    page.getByRole("heading", { name: w.prepare }).or(page.getByRole("heading", { name: w.singleDose })),
  ).toBeVisible();
  if (dose !== undefined) await page.getByLabel(w.dose, { exact: true }).fill(dose);
}

/**
 * Open the check flow for a protocol and fill the label step and the panel. Values left out stay
 * empty: without label values the protocol concentration applies.
 */
export async function startCheck(
  page: Page,
  {
    medication = "Adrenalin",
    weight,
    protocol,
    rate,
    labelAmount,
    labelVolume,
    prescribed,
    runningFor,
    language = "de",
  }: {
    medication?: string;
    weight: string;
    protocol: string;
    rate?: string;
    labelAmount?: string;
    labelVolume?: string;
    prescribed?: string;
    runningFor?: string;
    language?: Language;
  },
) {
  const w = WORDS[language];
  await chooseProtocol(page, "/check", medication, weight, protocol, language);
  if (labelAmount !== undefined) await page.getByLabel(w.labelAmount).fill(labelAmount);
  if (labelVolume !== undefined) await page.getByLabel(w.labelVolume).fill(labelVolume);
  await page.getByRole("button", { name: w.labelNext, exact: true }).click();
  await expect(page.getByRole("heading", { name: w.check })).toBeVisible();
  if (rate !== undefined) await page.getByLabel(w.rate).fill(rate);
  if (runningFor !== undefined) await page.getByLabel(w.runningFor).fill(runningFor);
  if (prescribed !== undefined) await page.getByLabel(w.prescribed).fill(prescribed);
}

/** Withdraw the published version of a protocol through the API, signed in as the approver. */
export async function withdrawVersion(request: APIRequestContext, protocolName: string) {
  expect((await request.post("/api/auth/login", { data: APPROVER })).ok()).toBe(true);
  const protocols: {
    title: { text: string };
    versions: { version_id: string; state: string }[];
  }[] = await (await request.get("/api/protocols")).json();
  const published = protocols
    .find((p) => p.title.text === protocolName || p.title.text.endsWith(` · ${protocolName}`))
    ?.versions.find((v) => v.state === "published");
  if (!published) throw new Error(`no published version of ${protocolName}`);
  const withdrawn = await request.post(`/api/versions/${published.version_id}/withdraw`, {
    data: { reason: "e2e: withdrawn between two requests", fallback_note: "Papiertabelle (fictitious)" },
  });
  expect(withdrawn.ok()).toBe(true);
}
