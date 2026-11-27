import { expect, type Page, test } from "@playwright/test";
import { startCalculation, withdrawVersion } from "./helpers";

async function openCountercheck(page: Page) {
  await startCalculation(page, { weight: "2.4", protocol: "Adrenalin 30 µg/ml · G 5 % · < 10 kg", dose: "0.02", language: "en" });
  await page.getByRole("button", { name: "Cross-check", exact: true }).click();
  await expect(page.getByTestId("cross-rate")).toBeVisible();
}

for (const reason of ["withdrawn", "superseded"]) {
  test(`countercheck shows ${reason} instead of success`, async ({ page }) => {
    await openCountercheck(page);
    await page.route("**/api/counterchecks", async (route) => {
      const reply = await (await route.fetch()).json();
      await route.fulfill({ json: { status: "unavailable", request_id: reply.request_id, reason, fallback_note: "Use the fictitious paper table", since: null } });
    });
    await page.getByLabel("Rate read on the pump").fill("0.096");
    await page.getByRole("button", { name: "Compare", exact: true }).click();
    await expect(page.getByText("Use the fictitious paper table", { exact: false })).toBeVisible();
    await expect(page.getByText("Same as calculated.", { exact: true })).toHaveCount(0);
    await expect(page.getByTestId("cross-rate")).toHaveCount(0);
  });
}

test("countercheck shows blocking findings instead of success", async ({ page }) => {
  await openCountercheck(page);
  await page.route("**/api/counterchecks", async (route) => {
    const reply = await (await route.fetch()).json();
    await route.fulfill({ json: { status: "blocked", request_id: reply.request_id, trace: reply.trace, version: reply.version,
      findings: [{ code: "label_incomplete", severity: "block", message: "incomplete label", params: {} }] } });
  });
  await page.getByLabel("Rate read on the pump").fill("0.096");
  await page.getByRole("button", { name: "Compare", exact: true }).click();
  await expect(page.getByRole("list", { name: "Findings" })).toBeVisible();
  await expect(page.getByText("Same as calculated.", { exact: true })).toHaveCount(0);
});

for (const restore of [false, true]) {
  test(`countercheck rejects a delayed reply after editing (restore: ${restore})`, async ({ page }) => {
    await openCountercheck(page);
    let release = () => {};
    let received = () => {};
    let completed = () => {};
    const held = new Promise<void>((resolve) => { release = resolve; });
    const requested = new Promise<void>((resolve) => { received = resolve; });
    const finished = new Promise<void>((resolve) => { completed = resolve; });
    await page.route("**/api/counterchecks", async (route) => {
      const response = await route.fetch();
      received();
      await held;
      try { await route.fulfill({ response }); } finally { completed(); }
    }, { times: 1 });
    const field = page.getByLabel("Rate read on the pump");
    await field.fill("0.2");
    await page.getByRole("button", { name: "Compare", exact: true }).click();
    await requested;
    await field.fill("0.096");
    if (restore) await field.fill("0.2");
    release();
    await finished;
    await expect(page.getByRole("button", { name: "Compare", exact: true })).toBeEnabled();
    await expect(page.getByText("Same as calculated.", { exact: true })).toHaveCount(0);
    await expect(page.getByText("Differs from the calculation.", { exact: true })).toHaveCount(0);
    await page.getByRole("button", { name: "Compare", exact: true }).click();
    await expect(page.getByText(restore ? "Differs from the calculation." : "Same as calculated.", { exact: true })).toBeVisible();
  });
}

test("countercheck preserves a successful independent comparison", async ({ page }) => {
  await openCountercheck(page);
  await page.getByLabel("Rate read on the pump").fill("0.096");
  await page.getByRole("button", { name: "Compare", exact: true }).click();
  await expect(page.getByText("Same as calculated.", { exact: true })).toBeVisible();
  await expect(page.getByRole("alert").filter({ hasText: "Same as calculated." }))
    .toContainText("Delivered dose (calculated): 0.02 µg/kg/min");
});

test("leaving a countercheck discards its pending comparison", async ({ page }) => {
  await openCountercheck(page);
  let release = () => {};
  let received = () => {};
  let completed = () => {};
  const held = new Promise<void>((resolve) => { release = resolve; });
  const requested = new Promise<void>((resolve) => { received = resolve; });
  const finished = new Promise<void>((resolve) => { completed = resolve; });
  await page.route("**/api/counterchecks", async (route) => {
    const response = await route.fetch();
    received();
    await held;
    try { await route.fulfill({ response }); } finally { completed(); }
  }, { times: 1 });
  await page.getByLabel("Rate read on the pump").fill("0.096");
  await page.getByRole("button", { name: "Compare", exact: true }).click();
  await requested;
  await page.locator('a[href="/check"]').first().click();
  // The patient step clears the saved case on mount; leaving before it renders made this flaky.
  await expect(page.getByRole("radio", { name: "Adrenalin", exact: true })).toBeVisible();
  await page.locator('a[href="/cross-check"]').first().click();
  release();
  await finished;
  // Entering the patient step of another flow intentionally clears the saved case.
  await expect(page.getByText("There is no calculation in this window.", { exact: false })).toBeVisible();
  await expect(page.getByTestId("cross-rate")).toHaveCount(0);
  await expect(page.getByText("Same as calculated.", { exact: true })).toHaveCount(0);
  await openCountercheck(page);
  await expect(page.getByLabel("Rate read on the pump")).toHaveValue("");
  await expect(page.getByText("Same as calculated.", { exact: true })).toHaveCount(0);
  await page.getByLabel("Rate read on the pump").fill("0.096");
  await page.getByRole("button", { name: "Compare", exact: true }).click();
  await expect(page.getByText("Same as calculated.", { exact: true })).toBeVisible();
});

test("countercheck refuses a withdrawn protocol through the real API", async ({ page, request }) => {
  // A private copy keeps the seeded protocol available to other tests.
  expect((await request.post("/api/auth/login", { data: { username: "editor", password: "dev-editor-password" } })).ok()).toBe(true);
  const protocols = await (await request.get("/api/protocols")).json();
  const original = protocols.find((p: { title: { text: string } }) => p.title.text === "Adrenalin 30 µg/ml · G 5 % · < 10 kg");
  const { content } = await (await request.get(`/api/versions/${original.versions[0].version_id}`)).json();
  const medication = await (await request.post("/api/office/medications", { data: { name: "Countercheck test drug", active_ingredient: "fictitious" } })).json();
  const created = await request.post("/api/protocols", { data: { medication_id: medication.id, name: "Countercheck test protocol", content } });
  expect(created.ok()).toBe(true);
  const protocol = await created.json();
  expect((await request.post(`/api/versions/${protocol.id}/submit`)).ok()).toBe(true);
  expect((await request.post("/api/auth/login", { data: { username: "approver", password: "dev-approver-password" } })).ok()).toBe(true);
  const today = (await (await request.get(`/api/versions/${protocol.id}`)).json()).today;
  expect((await request.post(`/api/versions/${protocol.id}/approve`, { data: { effective_from: today } })).ok()).toBe(true);
  await startCalculation(page, { medication: "Countercheck test drug", weight: "2.4", protocol: "Countercheck test protocol", dose: "0.02", language: "en" });
  await page.getByRole("button", { name: "Cross-check", exact: true }).click();
  await withdrawVersion(request, "Countercheck test protocol");
  await page.getByLabel("Rate read on the pump").fill("0.096");
  await page.getByRole("button", { name: "Compare", exact: true }).click();
  await expect(page.getByText("This protocol version has been withdrawn.")).toBeVisible();
  await expect(page.getByText("Papiertabelle (fictitious)", { exact: false })).toBeVisible();
  await expect(page.getByText("Same as calculated.", { exact: true })).toHaveCount(0);
});

test("choosing a device step supplies an intended setting for the independent comparison", async ({ page }) => {
  await startCalculation(page, { weight: "2.4", protocol: "Adrenalin 30 µg/ml · G 5 % · < 10 kg", dose: "0.02", language: "en" });
  const setting = page.getByLabel("Pump setting", { exact: true });
  await expect(setting).toHaveValue("");
  await expect(page.getByRole("heading", { name: "Settable pump steps: choose one" })).toBeVisible();
  await page.getByRole("button", { name: /^0\.1 ml\/h/ }).click();
  await expect(setting).toHaveValue("0.1");
  await page.getByRole("button", { name: "Cross-check", exact: true }).click();
  const field = page.getByLabel("Rate read on the pump");
  await field.fill("0.1");
  await page.getByRole("button", { name: "Compare", exact: true }).click();
  await expect(page.getByText("Matches the intended setting.")).toBeVisible();
  await expect(page.getByTestId("rate-comparison")).toContainText("0.096 ml/h");
  await field.fill("0.09");
  await page.getByRole("button", { name: "Compare", exact: true }).click();
  await expect(page.getByText("Differs from the intended setting.")).toBeVisible();
  await expect(page.getByTestId("rate-comparison")).toContainText("-0.01 ml/h");
});
