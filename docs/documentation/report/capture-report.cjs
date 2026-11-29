// Capture verified report images from a disposable, freshly seeded loopback demo.
const fs = require('node:fs');
const path = require('node:path');
const { execFileSync } = require('node:child_process');

const repo = path.resolve(__dirname, '../../..');
const app = process.env.DOSEFRAME_CAPTURE_APP || repo;
const web = path.join(app, 'apps/doseframe-hospital/web');
const { chromium, expect: playwrightExpect } = require(require.resolve('@playwright/test', { paths: [web] }));
const expect = playwrightExpect.configure({ timeout: 60000 });
const baseURL = process.env.DOSEFRAME_CAPTURE_URL || 'http://127.0.0.1:3011';
const locale = process.env.DOSEFRAME_CAPTURE_LOCALE || 'en';
const withOffice = process.env.DOSEFRAME_CAPTURE_OFFICE !== '0';
const url = new URL(baseURL);
if (!['127.0.0.1', 'localhost', '[::1]'].includes(url.hostname) || url.protocol !== 'http:') {
  throw new Error('Capture requires a local HTTP demo with fictitious seed data.');
}
if (locale !== 'en') throw new Error('Report capture expects English; V3 also captures the pt-BR preview.');
const envFile = process.env.DOSEFRAME_CAPTURE_ENV;
const env = envFile ? { ...process.env, ...Object.fromEntries(
  fs.readFileSync(envFile, 'utf8').split(/\r?\n/).filter(line => /^[A-Z0-9_]+=/.test(line))
    .map(line => [line.slice(0, line.indexOf('=')), line.slice(line.indexOf('=') + 1)]),
) } : process.env;
if (!env.DOSEFRAME_WARD_ACCESS_TOKEN) throw new Error('Set DOSEFRAME_CAPTURE_ENV or a local ward token.');
const t = require(path.join(web, 'src/locales/en.json'));
const v3 = Boolean(t.title);
const out = process.env.DOSEFRAME_CAPTURE_OUT || path.join(__dirname, 'screenshots', v3 ? 'v3' : 'v2');
const revision = env.DOSEFRAME_CAPTURE_REVISION ||
  execFileSync('git', ['rev-parse', 'HEAD'], { cwd: app, encoding: 'utf8' }).trim();
const shots = [];
const checks = [];
const unavailable = v3 ? [] : ['08-syringe-label: V2 has a print result and label input, but no label-roll print layout.'];
fs.mkdirSync(out, { recursive: true });
fs.rmSync(path.join(out, 'manifest.json'), { force: true });

async function capture() {
  const browser = await chromium.launch({ headless: true });
  try {
    const context = await browser.newContext({ baseURL, viewport: { width: 900, height: 860 }, locale: 'en-GB' });
    if (!v3) await context.addInitScript(() => {
      localStorage.setItem('doseframe.language', 'en');
    });
    const page = await context.newPage();
    page.setDefaultTimeout(90000);
    page.setDefaultNavigationTimeout(90000);
    const errors = [];
    page.on('pageerror', error => errors.push({ path: new URL(page.url()).pathname, message: error.message }));
    const main = page.locator('main');
    const current = page.locator('[data-current="true"]');
    const exact = name => ({ name, exact: true });
    const button = name => page.getByRole('button', exact(name));
    const field = name => page.getByLabel(name, { exact: true });
    const text = value => page.getByText(value, { exact: true });
    const visible = locator => expect(locator).toBeVisible({ timeout: 120000 });
    async function shot(name, target = main, keepFocus = false) {
      if (!keepFocus) await page.evaluate(() => document.activeElement?.blur());
      if (v3 && name.includes('office')) await page.addStyleTag({ content: 'header{position:static!important}' });
      await page.evaluate(() => document.fonts.ready);
      await target.screenshot({ path: path.join(out, name + '.png'), animations: 'disabled' });
      shots.push(name);
    }
    async function english() {
      if (v3) {
        await page.getByTestId('language-menu').click();
        await page.getByRole('menuitemradio', exact('English')).click();
      }
    }
    async function patient(medication, weight, route = '/calculate') {
      await page.goto(route, { waitUntil: 'domcontentloaded' });
      await page.getByRole('radio', exact(v3 ? medication : medication + ' (fictitious)')).click();
      await field(t.prepare.weight).fill(weight);
    }
    async function list() {
      await button(t.picker.find).click();
      await visible(button(t.picker.confirm).first());
    }
    async function select(protocol) {
      const cards = page.locator('[data-slot="item"]');
      const card = typeof protocol === 'string'
        ? cards.filter({ has: page.locator('[data-protocol="' + protocol + '"]') })
        : cards.filter({ hasText: protocol });
      await card.getByRole('button', exact(t.picker.confirm)).click();
    }
    async function adrenalin() {
      await patient('Adrenalin', '2.4');
      await list();
      await select(v3 ? 'Adrenalin 30 µg/ml · G 5 % · < 10 kg' : /Adrenalin < 10 kg/);
    }

    await page.goto('/calculate', { waitUntil: 'domcontentloaded' });
    await english();
    await visible(field(t.ward.code));
    await shot('01-ward-gate');
    await field(t.ward.code).fill(env.DOSEFRAME_WARD_ACCESS_TOKEN);
    await button(t.ward.unlock).click();
    await visible(field(t.prepare.weight));

    await patient('Adrenalin', '2.4');
    await shot('02-medication-weight');
    await list();
    await shot('03-protocol');
    await select(v3 ? 'Adrenalin 30 µg/ml · G 5 % · < 10 kg' : /Adrenalin < 10 kg/);
    await shot('04-perfusor-inputs');
    await field(t.prepare.dose).fill('0.02');
    await expect(current.getByTestId('rate')).toContainText('0.096 ml/h');
    await expect(current.getByTestId('draw-volume')).toContainText('1.5 ml');
    await shot('05-perfusor-result', current);
    if (v3) {
      const steps = page.locator('section').filter({ has: text(t.prepare.setting_steps) }).first();
      await visible(steps);
      await steps.getByRole('button', { name: /0\.1 ml\/h/ }).click();
    } else {
      await field(t.prepare.setting).fill('0.1');
    }
    await expect(current).toContainText('+4.17 %');
    await shot('06-pump-steps', v3 ? main : current);
    checks.push('Exact rate and draw volume checked, plus 4.17% deviation at the entered or selected setting.');

    await button(t.prepare.cross_check).click();
    await field(t.cross.read_rate).fill('0.1');
    await button(t.cross.compare).click();
    await visible(text(v3 ? t.cross.same_setting : t.cross.same));
    await field(t.cross.read_rate).fill('0.09');
    await button(t.cross.compare).click();
    await visible(text(v3 ? t.cross.different_setting : t.cross.different));
    checks.push('Second-person check exercised with both matching and different readings.');

    await patient('Adrenalin', '2.4', '/check');
    await list();
    await select(v3 ? 'Adrenalin 30 µg/ml · G 5 % · < 10 kg' : /Adrenalin < 10 kg/);
    await field(t.check.label_amount).fill('1.5');
    await field(t.check.label_volume).fill('50');
    await button(t.check.label_next).click();
    await field(t.check.rate).fill('0.1');
    await field(t.check.running_for).fill('2');
    await expect(current.getByTestId('delivered')).toContainText('0.0208333');
    await text(t.result.details_title).first().click();
    await shot('07-reverse-check', current);
    checks.push('Running syringe and pump reading produce the expected delivered dose.');

    if (v3) {
      await adrenalin();
      await field(t.prepare.dose).fill('0.02');
      await field(t.prepare.setting).fill('0.1');
      await expect(current).toContainText('+4.17 %');
      await page.evaluate(() => { window.print = () => {}; });
      await button(t.syringe_label.print).click();
      await page.emulateMedia({ media: 'print' });
      const label = page.getByTestId('syringe-label');
      await expect(label).toContainText('FICTITIOUS');
      await shot('08-syringe-label', label);
      await page.emulateMedia({ media: 'screen' });
    }

    await patient('Ampicillin', '3.2');
    await list();
    await select(v3 ? /Ampicillin 100 mg\/ml/ : /Ampicillin, divided daily dose/);
    await field(t.single.daily_dose).fill('100');
    if (v3) {
      await visible(text(t.single.choices));
      await shot('09-single-dose');
      await page.getByRole('button', { name: /^110 mg/ }).click();
    }
    await expect(current.getByTestId('rounded')).toContainText('110 mg');
    if (!v3) await shot('09-single-dose', current);
    checks.push('Divided dose checked; V3 requires the user to select an offered amount.');

    await adrenalin();
    await field(t.prepare.dose).fill('20');
    await visible(text(t.result.blocked_title));
    await expect(page.getByTestId('rate')).toHaveCount(0);
    await shot('10-blocked');
    checks.push('Blocked calculation contains no rate.');

    if (v3) {
      const menu = page.getByTestId('language-menu');
      await menu.click();
      await page.getByRole('menuitemradio', exact('Português (prévia)')).click();
      await menu.click();
      const preview = page.getByRole('menuitemradio', exact('Português (prévia)'));
      await expect(preview).toHaveAttribute('aria-checked', 'true');
      // Take a clipped page image: Radix renders the open menu outside the header.
      const header = await page.locator('header').boundingBox();
      const popup = await page.getByRole('menu').boundingBox();
      await page.screenshot({
        path: path.join(out, 'ptbr-language-menu.png'),
        clip: { x: 0, y: 0, width: 900, height: Math.ceil(Math.max(header.height, popup.y + popup.height) + 12) },
        animations: 'disabled',
      });
      shots.push('ptbr-language-menu');
      await page.getByRole('menuitemradio', exact('English')).click();
      await expect(menu).toHaveAttribute('aria-expanded', 'false');
    }

    if (withOffice) {
      async function signIn(username, password) {
        if (!username || !password) throw new Error('Missing credentials for the two local test roles.');
        await field(t.office.username).fill(username);
        await field(t.office.password).fill(password);
        const response = page.waitForResponse(r => r.url().endsWith('/api/auth/login') && r.request().method() === 'POST');
        await button(t.office.login).click();
        expect((await response).ok()).toBe(true);
        await page.waitForURL(u => u.pathname.startsWith('/office'), { timeout: 90000 });
      }
      await page.goto('/login?next=/office', { waitUntil: 'domcontentloaded' });
      await signIn(env.WRITE_USER, env.WRITE_PASSWORD);
      await visible(button(t.office.new_protocol));
      await shot('11-office-overview');
      await button(t.office.new_protocol).click();
      const dialog = page.getByRole('dialog');
      await dialog.getByRole('combobox', exact(t.medication)).click();
      await page.getByRole('option', exact(v3 ? 'Midazolam' : 'Midazolam (fictitious)')).click();
      const name = 'Report example';
      await field(t.office.protocol_name).fill(name);
      await dialog.getByRole('combobox', exact(t.office.template)).click();
      await page.getByRole('option', { name: /Midazolam 1 mg\/ml/ }).first().click();
      await button(t.office.create_draft).click();
      await page.waitForURL(u => u.pathname.startsWith('/office/versions/'), { timeout: 120000 });
      await visible(page.getByRole('heading', { name: /Report example/ }));
      const versionId = page.url().split('/').pop();
      await field(t.office.reason).fill('Fictitious report demonstration');
      await button(t.office.save).first().click();
      await visible(text(t.office.saved));
      await shot('12-office-draft', main.locator('> div').first());
      await button(t.office.submit).click();
      await visible(text(t.office.submitted));
      await page.getByRole('button', { name: /Account/ }).first().click();
      await page.getByRole('menuitem', exact(t.office.logout)).click();
      await signIn(env.APPROVE_USER, env.APPROVE_PASSWORD);
      await visible(button(t.office.approve));
      await shot('13-office-review', main.locator('> div').first());
      await button(t.office.approve).click();
      await visible(text(t.office.approved));
      await visible(text('Published').first());
      await shot('14-office-approved', main.locator('> div').first());
      await patient('Midazolam', '2.4');
      await list();
      const published = page.locator('[data-slot="item"]').filter({ hasText: name });
      await visible(published);
      await shot('15-protocol-name-badge', published);
      const withdrawal = await page.request.post('/api/versions/' + versionId + '/withdraw', {
        data: { reason: 'Capture completed', fallback_note: 'Fictitious protocol withdrawn' },
      });
      if (!withdrawal.ok()) throw new Error('Withdrawing the test protocol failed: HTTP ' + withdrawal.status());
      checks.push('A different user approved the test draft; it appeared at bedside and was then withdrawn.');
    }

    // Login can recover from a text hydration mismatch when English is persisted.
    const hydration = 'Hydration failed because the server rendered text';
    const knownErrors = errors.filter(error => error.path === '/login' && error.message.includes(hydration));
    const unexpectedErrors = errors.filter(error => !knownErrors.includes(error));
    if (unexpectedErrors.length) throw new Error('Unexpected browser errors: ' + unexpectedErrors.map(error =>
      error.path + ' ' + error.message.split('\n')[0],
    ).join('; '));
    fs.writeFileSync(path.join(out, 'manifest.json'), JSON.stringify({
      baseURL, revision, locale, office: withOffice, checks, shots, unavailable,
      recoveredLoginHydrationErrors: knownErrors.length, passed: true,
    }, null, 2) + '\n');
    console.log(`Captured and verified ${shots.length} English/preview screenshots.`);
  } finally {
    await browser.close();
  }
}

capture().catch(error => {
  // Playwright's call log can contain filled test credentials.
  console.error(String(error.message).split('\n').slice(0, 5).join('\n'));
  process.exitCode = 1;
});
