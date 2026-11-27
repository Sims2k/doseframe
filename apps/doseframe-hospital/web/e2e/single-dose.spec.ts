import { expect, test } from "@playwright/test";
import { startCalculation } from "./helpers";

/** The divided-dose panel: rounded dose, volume, deviation, path (AT-20, AT-25, AT-11, V2-20). */

test("ampicillin: rounded dose, volume, deviation, calculation path, URL clean (AT-20, AT-11)", async ({ page }) => {
  const urls: string[] = [];
  page.on("framenavigated", (f) => urls.push(f.url()));
  await startCalculation(page, { medication: "Ampicillin", weight: "3,2", protocol: "Ampicillin 100 mg/ml · 2-ml-Spritze · < 10 kg" });
  await expect(page.getByText("Einzeldosis (aufgeteilte Tagesdosis)")).toBeVisible();
  await page.getByLabel("Tagesdosis", { exact: true }).fill("100");
  await expect(page.getByRole("button", { name: /Kopieren|Copy/ })).toBeDisabled();
  await page.getByRole("button", { name: /^110 mg/ }).click();
  await expect(page.getByTestId("rounded")).toHaveText(/110 mg/);
  await expect(page.getByText(/1,1 ml aus Ampicillin 100 mg\/ml/)).toBeVisible();
  await expect(page.getByTestId("exact")).toContainText("+3,1 %");
  await expect(page.getByTestId("doses-per-day")).toHaveText("Gaben pro Tag: 3");
  await page.getByText("Details").click();
  await expect(page.getByTestId("path")).toContainText("3 Gaben");
  // Path, query and fragment only: the test server's own port is 3100.
  for (const url of urls) {
    const { pathname, search, hash } = new URL(url);
    expect(pathname + search + hash).not.toMatch(/3[.,]2|100|weight=|dose=/);
  }
});

test("ampicillin in English: rounded dose, volume, deviation, calculation path (AT-20)", async ({ page }) => {
  await startCalculation(page, {
    medication: "Ampicillin",
    weight: "3.2",
    protocol: "Ampicillin 100 mg/ml · 2-ml-Spritze · < 10 kg",
    language: "en",
  });
  await page.getByLabel("Daily dose", { exact: true }).fill("100");
  await expect(page.getByRole("button", { name: /Kopieren|Copy/ })).toBeDisabled();
  await page.getByRole("button", { name: /^110 mg/ }).click();
  await expect(page.getByTestId("rounded")).toHaveText(/110 mg/);
  await expect(page.getByText(/draw up 1\.1 ml from Ampicillin 100 mg\/ml/)).toBeVisible();
  await expect(page.getByTestId("exact")).toContainText("+3.1 %");
  await expect(page.getByTestId("doses-per-day")).toHaveText("Administrations per day: 3");
  await page.getByText("Details").click();
  await expect(page.getByTestId("path")).toContainText("3 administrations");
});

test("not drawable shows no number (AT-25)", async ({ page }) => {
  await startCalculation(page, { medication: "Ampicillin", weight: "0,3", protocol: "Ampicillin 100 mg/ml · 2-ml-Spritze · < 10 kg" });
  await page.getByLabel("Tagesdosis", { exact: true }).fill("0,1");
  await expect(page.getByText(/nicht genau aufziehbar/i)).toBeVisible();
  await expect(page.getByTestId("rounded")).toHaveCount(0);
});

test("reload drops the case and starts over", async ({ page }) => {
  await startCalculation(page, { medication: "Ampicillin", weight: "3,2", protocol: "Ampicillin 100 mg/ml · 2-ml-Spritze · < 10 kg" });
  await page.reload();
  await expect(page.getByLabel("Tagesdosis", { exact: true })).toHaveCount(0);
});

test("divided dose in English: previous result only while pending, never current, copied or printed (V2-20)", async ({
  page,
}) => {
  await startCalculation(page, {
    medication: "Ampicillin",
    weight: "3.2",
    protocol: "Ampicillin 100 mg/ml · 2-ml-Spritze · < 10 kg",
    language: "en",
  });
  await expect(page.getByText("Single dose (divided daily dose)")).toBeVisible();
  await page.getByLabel("Daily dose", { exact: true }).fill("100");
  await expect(page.getByRole("heading", { name: "Drawable amounts: choose one" })).toBeVisible();
  await expect(page.locator('[aria-pressed="true"]')).toHaveCount(0);
  await page.getByRole("button", { name: /^110 mg/ }).click();
  await expect(page.locator("[data-current='true']").getByTestId("rounded")).toHaveText(/110 mg/);
  await expect(page.getByText(/draw up 1\.1 ml from Ampicillin 100 mg\/ml/)).toBeVisible();
  await expect(page.getByTestId("exact")).toContainText("+3.1 %");
  await expect(page.getByText(/version \d/i)).toBeHidden();
  let release = () => {};
  const held = new Promise<void>((resolve) => {
    release = resolve;
  });
  await page.route("**/api/single-dose-calculations", async (route) => {
    await held;
    await route.continue();
  });
  try {
    await page.getByLabel("Daily dose", { exact: true }).fill("150");
    const previous = page.getByRole("group", { name: "previous result" });
    await expect(previous).toBeVisible();
    await expect(previous.getByTestId("rounded")).toHaveCount(0);
    await expect(page.locator("[data-current='true']")).toHaveCount(0);
    await expect(page.getByRole("button", { name: "Copy" })).toBeDisabled();
    await expect(page.getByRole("button", { name: "Print", exact: true })).toBeDisabled();
    await page.emulateMedia({ media: "print" });
    await expect(page.locator("[data-current='false']")).toBeHidden();
    await expect(page.getByText("No current result")).toBeVisible();
    await page.emulateMedia({ media: "screen" });
  } finally {
    release();
  }
  await expect(page.getByRole("button", { name: /^160 mg/ })).toBeVisible();
  await expect(page.getByRole("button", { name: "Copy" })).toBeDisabled();
  await page.getByRole("button", { name: /^160 mg/ }).click();
  await expect(page.locator("[data-current='true']").getByTestId("rounded")).toHaveText(/160 mg/);
  await expect(page.locator("[data-current='false']")).toHaveCount(0);
});

test("the syringe label is available only for the chosen dose", async ({ page }) => {
  await startCalculation(page, {
    medication: "Ampicillin", weight: "3.2", protocol: "Ampicillin 100 mg/ml · 2-ml-Spritze · < 10 kg", language: "en",
  });
  await page.getByLabel("Daily dose", { exact: true }).fill("100");
  await expect(page.getByRole("heading", { name: "Drawable amounts: choose one" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Print syringe label" })).toBeDisabled();
  await page.getByRole("button", { name: /^110 mg/ }).click();
  await page.evaluate(() => { window.print = () => {}; });
  await page.getByRole("button", { name: "Print syringe label" }).click();
  await page.emulateMedia({ media: "print" });
  await expect(page.getByTestId("syringe-label")).toContainText("110 mg");
  await expect(page.getByTestId("syringe-label")).toContainText("1.1 ml");
});

test("a new text edit clears a choice even when the decimal value is unchanged", async ({ page }) => {
  await startCalculation(page, {
    medication: "Ampicillin", weight: "3.2", protocol: "Ampicillin 100 mg/ml · 2-ml-Spritze · < 10 kg", language: "en",
  });
  const dose = page.getByLabel("Daily dose", { exact: true });
  await dose.fill("100.0");
  await page.getByRole("button", { name: /^110 mg/ }).click();
  await expect(page.getByRole("button", { name: "Copy", exact: true })).toBeEnabled();
  await dose.fill("100,0");
  await expect(page.getByRole("button", { name: "Copy", exact: true })).toBeDisabled();
  await expect(page.getByRole("button", { name: "Print syringe label" })).toBeDisabled();
  await expect(page.locator('[aria-pressed="true"]')).toHaveCount(0);
});
