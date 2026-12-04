import { readFileSync } from 'node:fs';
import { expect, test, type Browser, type Page } from '@playwright/test';
import { ERP_IS_DEMO, NEEDS_DEMO } from './erp-target';

// Admin commerce screens against the local stack (demo ERPNext + dev database). Uses the local test admin.
const PASSWORD = readFileSync(new URL('../../../data/secrets/break-glass-admin.txt', import.meta.url), 'utf8').trim();
const SHOTS = process.env.E2E_SHOTS;

test.describe('admin commerce @desktop-only', () => {
  test.skip(({ isMobile }) => isMobile, 'desktop admin flows');
  test.describe.configure({ mode: 'serial' });
  let page: Page;
  const errors: string[] = [];
  test.beforeAll(async ({ browser }: { browser: Browser }) => {
    page = await (await browser.newContext({ viewport: { width: 1440, height: 900 } })).newPage();
    page.on('pageerror', (e) => errors.push(e.message));
    page.on('console', (m) => { if (m.type() === 'error' && !/Failed to load resource/.test(m.text())) errors.push(`console: ${m.text().slice(0, 300)}`); });
    await page.goto('/admin');
    await page.getByLabel('Email').fill('admin@honeish.local');
    await page.getByLabel('Password').fill(PASSWORD);
    await page.getByRole('button', { name: 'Sign in' }).click();
    await expect(page.getByRole('navigation', { name: 'Admin' })).toBeVisible();
  });
  test.afterAll(async () => { await page?.context().close(); });

  test('commerce sections render', async () => {
    for (const [s, h] of [['orders', 'Orders'], ['customers', 'Customers'], ['inventory', 'Inventory'], ['sales', 'Sales'], ['coupons', 'Coupons'], ['mailbox', 'Customer messages']]) {
      await page.goto(`/admin/${s}`);
      await expect(page.getByRole('heading', { level: 1, name: h })).toBeVisible();
      await expect(page.locator('.notice.bad[role=alert]')).toHaveCount(0);
      if (SHOTS) await page.screenshot({ path: `${SHOTS}/admin-${s}.png`, fullPage: true });
    }
    expect(errors).toEqual([]);
  });

  test('order drawer shows lines, ERPNext documents and timeline', async () => {
    await page.goto('/admin/orders');
    const first = page.locator('table.grid tbody tr td button.btn.ghost').first();
    await expect(first).toBeVisible();
    await first.click();
    const drawer = page.getByRole('dialog');
    await expect(drawer.getByRole('heading', { name: 'Items' })).toBeVisible();
    await expect(drawer.getByRole('heading', { name: 'ERPNext documents' })).toBeVisible();
    await expect(drawer.getByRole('heading', { name: 'Timeline' })).toBeVisible();
    if (SHOTS) await page.screenshot({ path: `${SHOTS}/admin-order-drawer.png` });
    await drawer.getByRole('button', { name: 'Close' }).click();
  });

  test('sales shows KPI cards and breakdowns', async () => {
    await page.goto('/admin/sales');
    await expect(page.locator('.card').first()).toBeVisible();
    await expect(page.getByRole('heading', { name: 'By flavour' })).toBeVisible();
  });

  test('executive dashboard: KPIs, charts, presets, drill-down, export, search', async () => {
    test.skip(!ERP_IS_DEMO, NEEDS_DEMO);
    await page.goto('/admin');
    await expect(page.getByRole('heading', { level: 1, name: 'Business overview' })).toBeVisible();
    await expect(page.locator('.kpi').first()).toBeVisible();
    for (const t of ['Net sales over time', 'Order status', 'Top products', 'Sales by packaging format', 'Customer acquisition', 'Available stock by product', 'Sales by state']) {
      await expect(page.locator('figcaption', { hasText: t })).toBeVisible();
    }
    await expect(page.getByRole('heading', { name: 'Needs attention' })).toBeVisible();
    if (SHOTS) await page.screenshot({ path: `${SHOTS}/admin-dashboard.png`, fullPage: true });
    // accessible data table behind each chart
    await page.locator('figure', { hasText: 'Order status' }).getByText('Data table').click();
    await expect(page.locator('figure', { hasText: 'Order status' }).locator('table')).toBeVisible();
    // preset changes the range
    const before = await page.locator('.range-note').innerText();
    await page.getByRole('button', { name: 'Last 7 days' }).click();
    await expect(page.locator('.range-note')).not.toHaveText(before);
    await page.getByRole('button', { name: 'Last 90 days' }).click();
    // export
    const dl = page.waitForEvent('download');
    await page.getByRole('button', { name: 'Export CSV' }).click();
    expect((await dl).suggestedFilename()).toMatch(/^honeish-dashboard-.*\.csv$/);
    // drill-down from the status chart legend to the filtered order list
    await page.locator('figure', { hasText: 'Order status' }).getByRole('link', { name: /Delivered/ }).click();
    await expect(page).toHaveURL(/\/admin\/orders\?status=delivered/);
    await expect(page.getByRole('button', { name: /^delivered/ })).toHaveAttribute('aria-pressed', 'true');
    // global search
    await page.getByLabel('Search orders, customers, enquiries, tickets and products').fill('demo.customer001');
    await expect(page.locator('.gs-list')).toContainText('Customer');
    expect(errors).toEqual([]);
  });
});

