import { expect, test } from "@playwright/test";
import { startCheck } from "./helpers";

/** The check panel for a running perfusor (V2-04, V2-05, V2-08, V2-20). */

test("check panel: label locked, estimate, weight change, no preparation (AT-19, AT-28)", async ({ page }) => {
  await startCheck(page, { weight: "2,4", protocol: "Adrenalin < 10 kg", rate: "0,10", labelAmount: "1,5", labelVolume: "50" });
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

test("prescribed-dose comparison still works", async ({ page }) => {
  await startCheck(page, { weight: "2,4", protocol: "Adrenalin < 10 kg", rate: "0,096", prescribed: "0,02" });
  await expect(page.getByTestId("deviation")).toHaveText(/0 %/);
});

test("the previous result while the next is calculated is muted, not exported and not printed (AT-30)", async ({ page }) => {
  await startCheck(page, { weight: "2,4", protocol: "Adrenalin < 10 kg", rate: "0,096" });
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
