import { execFileSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import AxeBuilder from '@axe-core/playwright';
import { expect, test, type Page } from '@playwright/test';
import { API_DIR, ERP_IS_DEMO, NEEDS_DEMO } from './erp-target';

// Shop journeys against the local stack (API + demo ERPNext). All customers use @example.com (demo, mail suppressed).
const ADMIN_PW = readFileSync(new URL('../../../data/secrets/break-glass-admin.txt', import.meta.url), 'utf8').trim();
const PRODUCT = '/en/collection/ginger-honey-glass-jars-500-g';
const sql = (q: string) => execFileSync('docker', ['exec', 'honeish-db-1', 'psql', '-U', 'honeish', '-d', 'honeish', '-tAc', q], { encoding: 'utf8' }).trim();
const main = (p: Page) => p.locator('#main form').first();
const CONNECTOR = ['run', 'python', '-m', 'app.erp.connector', '--once', '--require-demo'];
const uid = () => `${Date.now().toString(36)}${Math.random().toString(36).slice(2, 6)}`;

async function axe(page: Page) {
  const r = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21aa', 'wcag22aa']).analyze();
  expect(r.violations.map((v) => `${v.id}: ${v.nodes.length}`)).toEqual([]);
}
async function addToCart(page: Page, path = PRODUCT, qty = 1) {
  await page.goto(path);
  if (qty > 1) await page.getByLabel('Quantity').fill(String(qty));
  await page.getByRole('button', { name: 'Add to cart' }).click();
  await expect(page.getByRole('link', { name: 'View cart' })).toBeVisible();
}
async function fillAddress(page: Page) {
  await main(page).getByLabel('Full name').fill('DEMO E2E Buyer');
  await main(page).getByLabel('Mobile number').fill('+91 0000 000777');
  await main(page).getByLabel('Address line 1').fill('DEMO 7 Test Lane');
  await main(page).getByLabel('City').fill('Bengaluru');
  await main(page).getByLabel('State').fill('Karnataka');
  await main(page).getByLabel('PIN code').fill('560001');
}
async function simulate(page: Page, outcome: 'Payment succeeds' | 'Payment fails') {
  await expect(page).toHaveURL(/\/checkout\/pay\//);
  await expect(page.getByText('Simulated payment · sandbox')).toBeVisible();
  await page.getByRole('button', { name: outcome }).click();
  await expect(page).toHaveURL(/\/account\/orders\/HON-/);
}

test.describe('shop', () => {
  test.skip(!ERP_IS_DEMO, NEEDS_DEMO);
  test('guest buys with free-shipping coupon, pays, sees confirmation', async ({ page }) => {
    await addToCart(page, PRODUCT, 2);
    await page.goto('/en/cart');
    await expect(page.getByRole('heading', { name: 'Order summary' })).toBeVisible();
    await page.getByLabel('Coupon code').fill('demo-freeship');
    await page.getByRole('button', { name: 'Apply' }).click();
    await expect(page.locator('.totals')).toContainText('Free');
    await axe(page);
    await page.getByRole('link', { name: 'Checkout' }).click();
    await main(page).getByLabel('Email').fill(`e2e.guest.${uid()}@example.com`);
    await fillAddress(page);
    await page.getByRole('checkbox', { name: /terms of sale/ }).check();
    await axe(page);
    await page.getByRole('button', { name: /Place order/ }).click();
    await simulate(page, 'Payment succeeds');
    await expect(page.getByRole('status').filter({ hasText: 'payment was received' })).toBeVisible();
    await expect(page.locator('.progress [aria-current="step"]')).toHaveText('Confirmed');
    await axe(page);
  });

  test('failed payment keeps the order and can be retried', async ({ page }) => {
    await addToCart(page);
    await page.goto('/en/checkout');
    await main(page).getByLabel('Email').fill(`e2e.retry.${uid()}@example.com`);
    await fillAddress(page);
    await page.getByRole('checkbox', { name: /terms of sale/ }).check();
    await page.getByRole('button', { name: /Place order/ }).click();
    await simulate(page, 'Payment fails');
    await expect(page.locator('.notice.error')).toContainText('did not go through');
    await page.getByRole('button', { name: 'Pay now' }).click();
    await simulate(page, 'Payment succeeds');
    await expect(page.getByText('Paid', { exact: false }).first()).toBeVisible();
  });

  test('guest cancels an unpaid order', async ({ page }) => {
    await addToCart(page);
    await page.goto('/en/checkout');
    await main(page).getByLabel('Email').fill(`e2e.cancel.${uid()}@example.com`);
    await fillAddress(page);
    await page.getByRole('checkbox', { name: /terms of sale/ }).check();
    await page.getByRole('button', { name: /Place order/ }).click();
    await expect(page).toHaveURL(/\/checkout\/pay\//);
    const number = await page.getByText(/Order HON-/).innerText();
    await page.goto(`/en/account/orders/${number.replace('Order ', '').trim()}`);
    page.once('dialog', (d) => d.accept());
    await page.getByRole('button', { name: 'Cancel order' }).click();
    await expect(page.getByText('This order was cancelled')).toBeVisible();
  });
});

test.describe('empty states', () => {
  test('empty cart: shared state, flavour links, no guest 401 noise, accessible', async ({ page }) => {
    const errors: string[] = [];
    page.on('console', (m) => { if (m.type() === 'error') errors.push(m.text()); });
    await page.goto('/en/cart');
    const state = page.locator('.empty-state');
    await expect(state.getByRole('heading', { name: 'Your cart is empty' })).toBeVisible();
    await expect(state).toHaveAttribute('role', 'status');
    await expect(state.getByRole('navigation', { name: 'Shop by flavour' }).getByRole('link')).toHaveCount(5);
    await axe(page);
    expect(errors, 'guests must not trigger 401 console errors').toEqual([]);
  });

  test('removing the last item announces the empty state and moves focus to it', async ({ page }) => {
    test.skip(!ERP_IS_DEMO, NEEDS_DEMO);
    await addToCart(page);
    await page.goto('/en/cart');
    await page.getByRole('button', { name: /^Remove/ }).click();
    const heading = page.locator('.empty-state').getByRole('heading', { name: 'Your cart is empty' });
    await expect(heading).toBeFocused();
    await expect(page.locator('.empty-state')).not.toHaveClass(/enter/);
  });
});

test.describe('customer account, fulfilment and ERPNext @desktop-only', () => {
  test.skip(({ isMobile }) => isMobile, 'one full account journey is enough');
  test.skip(!ERP_IS_DEMO, NEEDS_DEMO);
  test.describe.configure({ mode: 'serial' });
  const email = `e2e.account.${uid()}@example.com`;
  const password = `E2e-${uid()}-password`;
  let number = '';
  // the local stack shares one client fingerprint across runs: clear its shop rate counters (production keeps them)
  test.beforeAll(() => { sql("delete from rate_counter where bucket in ('register','customer_login','checkout','forgot')"); });

  test('register, verify, sign in, buy with a saved address', async ({ page }) => {
    await page.goto('/en/account/register');
    await main(page).getByLabel('Full name').fill('DEMO E2E Account');
    await main(page).getByLabel('Email').fill(email);
    await main(page).getByLabel('Password', { exact: true }).fill(password);
    await main(page).getByLabel('Repeat password').fill(password);
    await page.getByRole('checkbox', { name: /accept/ }).check();
    await axe(page);
    await page.getByRole('button', { name: 'Create account' }).click();
    await expect(page.getByText('Check your email')).toBeVisible();
    const body = sql(`select body from mail_message where "to"='${email}' and template='verify_email' order by created_at desc limit 1`);
    const token = /token=([\w-]+)/.exec(body)![1];
    await page.goto(`/en/account/verify?token=${token}`);
    await page.getByRole('button', { name: 'Confirm my email address' }).click();
    await expect(page.getByText('Your email is confirmed')).toBeVisible();
    await main(page).getByLabel('Email').fill(email);
    await main(page).getByLabel('Password').fill(password);
    await page.getByRole('button', { name: 'Sign in' }).click();
    await expect(page).toHaveURL(/\/en\/account/);
    await expect(page.getByText(`Signed in as`)).toBeVisible();

    await page.goto('/en/account?tab=addresses');
    await page.getByRole('button', { name: 'Add an address' }).click();
    await main(page).getByLabel('Label (e.g. Home)').fill('Home');
    await main(page).getByLabel('Full name').fill('DEMO E2E Account');
    await main(page).getByLabel('Mobile').fill('+91 0000 000778');
    await main(page).getByLabel('Address line 1').fill('DEMO 8 Test Lane');
    await main(page).getByLabel('City').fill('Chennai');
    await main(page).getByLabel('State').fill('Tamil Nadu');
    await main(page).getByLabel('PIN code').fill('600001');
    await page.getByRole('button', { name: 'Save address' }).click();
    await expect(page.locator('.addr-list')).toContainText('Chennai');

    await page.goto(PRODUCT);
    await page.getByRole('button', { name: 'Save to wishlist' }).click();
    await expect(page.getByRole('button', { name: 'Saved to wishlist' })).toBeVisible();
    await addToCart(page);
    await page.goto('/en/checkout');
    await expect(page.getByText(`Signed in as ${email}`)).toBeVisible();
    await page.getByRole('checkbox', { name: /terms of sale/ }).check();
    await page.getByRole('button', { name: /Place order/ }).click();
    await simulate(page, 'Payment succeeds');
    number = new URL(page.url()).pathname.split('/').pop()!;
    await page.goto('/en/account?tab=orders');
    await expect(page.locator('.order-list')).toContainText(number);
    await page.goto('/en/account?tab=wishlist');
    await expect(page.locator('.order-list')).toContainText('Ginger');
  });

  test('admin ships and delivers; ERPNext has the documents; customer requests a return', async ({ browser, page }) => {
    test.setTimeout(300_000); // two live connector cycles against ERPNext
    // push to ERPNext (Sales Order, Sales Invoice, Payment Entry, invoice PDF)
    execFileSync('uv', CONNECTOR, { cwd: API_DIR, stdio: 'ignore', timeout: 240_000 });
    const admin = await (await browser.newContext({ viewport: { width: 1440, height: 900 } })).newPage();
    await admin.goto('/admin');
    await admin.getByLabel('Email').fill('admin@honeish.local');
    await admin.getByLabel('Password').fill(ADMIN_PW);
    await admin.getByRole('button', { name: 'Sign in' }).click();
    await expect(admin.getByRole('navigation', { name: 'Admin' })).toBeVisible();
    await admin.goto('/admin/orders');
    await admin.getByLabel('Search orders', { exact: true }).fill(number);
    await admin.getByRole('button', { name: 'Search' }).click();
    await admin.getByRole('button', { name: number }).click();
    const drawer = admin.getByRole('dialog');
    await expect(drawer.locator('code').filter({ hasText: /^SAL-ORD-/ })).toBeVisible();
    await expect(drawer.locator('code').filter({ hasText: /^ACC-SINV-/ })).toBeVisible();
    await expect(drawer.locator('code').filter({ hasText: /^ACC-PAY-/ })).toBeVisible();
    await expect(drawer.getByRole('link', { name: 'ERPNext invoice (PDF)' })).toBeVisible();
    await drawer.getByRole('button', { name: 'Mark packed' }).click();
    await drawer.getByRole('button', { name: 'Ship…' }).click();
    await drawer.getByLabel('Carrier').fill('DEMO Courier');
    await drawer.getByLabel('Tracking number').fill('DEMOE2E123');
    await drawer.getByRole('button', { name: 'Confirm shipment' }).click();
    await drawer.getByRole('button', { name: 'Mark delivered' }).click();
    await expect(drawer.locator('.pill').first()).toHaveText('delivered');
    execFileSync('uv', CONNECTOR, { cwd: API_DIR, stdio: 'ignore', timeout: 240_000 });
    expect(sql(`select erp_delivery_note from shop_order where number='${number}'`)).toMatch(/^MAT-DN-/);
    await admin.context().close();

    await page.goto(`/en/account/login?next=/en/account/orders/${number}`);
    await main(page).getByLabel('Email').fill(email);
    await main(page).getByLabel('Password').fill(password);
    await page.getByRole('button', { name: 'Sign in' }).click();
    await expect(page.locator('.progress [aria-current="step"]')).toHaveText('Delivered');
    await expect(page.getByRole('link', { name: 'Download invoice (PDF)' })).toBeVisible();
    await page.getByRole('button', { name: 'Request a return' }).click();
    await page.getByLabel('What went wrong?').fill('DEMO e2e: the jar arrived with a cracked lid.');
    await page.getByRole('button', { name: 'Send return request' }).click();
    await expect(page.locator('.timeline')).toContainText('Return requested');
  });

  test('profile update and sign out', async ({ page }) => {
    await page.goto('/en/account/login');
    await main(page).getByLabel('Email').fill(email);
    await main(page).getByLabel('Password').fill(password);
    await page.getByRole('button', { name: 'Sign in' }).click();
    await expect(page.getByText('Signed in as')).toBeVisible();
    await page.goto('/en/account?tab=profile');
    await main(page).getByLabel('Full name').fill('DEMO E2E Renamed');
    await page.getByRole('button', { name: 'Save profile' }).click();
    await expect(page.getByText('Saved.')).toBeVisible();
    await axe(page);
    await page.getByRole('button', { name: 'Sign out' }).click();
    await expect(page.getByRole('link', { name: 'Sign in or create an account' })).toBeVisible();
  });
});
