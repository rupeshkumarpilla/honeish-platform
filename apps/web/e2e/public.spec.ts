import AxeBuilder from '@axe-core/playwright';
import { expect, test } from '@playwright/test';

const PAGES = ['/en', '/en/story', '/en/collection', '/en/collection/original-honey-glass-jars-500-g', '/en/showroom', '/en/lab-reports',
  '/en/journal', '/en/contact', '/en/b2b', '/en/careers', '/en/support', '/en/enquiry', '/en/legal/privacy-policy'];

for (const path of PAGES) {
  test(`${path} renders, has one h1, no horizontal overflow and passes axe (WCAG 2.2 AA)`, async ({ page }) => {
    const errors: string[] = [];
    page.on('pageerror', (e) => errors.push(e.message));
    const res = await page.goto(path);
    expect(res?.status()).toBe(200);
    await expect(page.locator('h1')).toHaveCount(1);
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    expect(overflow).toBeLessThanOrEqual(1);
    const axe = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21aa', 'wcag22aa']).exclude('canvas').analyze();
    expect(axe.violations.map((v) => `${v.id}: ${v.nodes.length}`)).toEqual([]);
    expect(errors).toEqual([]);
  });
}

test('root redirects to the default locale and unknown pages 404', async ({ page }) => {
  await page.goto('/');
  await expect(page).toHaveURL(/\/en$/);
  const res = await page.goto('/en/does-not-exist');
  expect(res?.status()).toBe(404);
});

test('desktop navigation stays on one line @desktop-only', async ({ page }) => {
  await page.goto('/en');
  const heights = await page.locator('.nav-primary a').evaluateAll((els) => els.map((e) => e.getBoundingClientRect().height));
  expect(heights.length).toBe(8);
  expect(Math.max(...heights)).toBeLessThan(40);
  const tops = await page.locator('.nav-primary a').evaluateAll((els) => els.map((e) => Math.round(e.getBoundingClientRect().top)));
  expect(new Set(tops).size).toBe(1);
});

test('mobile menu opens, traps background and closes with Escape', async ({ page, isMobile }) => {
  test.skip(!isMobile, 'mobile only');
  await page.goto('/en/story');
  await page.getByRole('button', { name: 'Menu' }).click();
  await expect(page.locator('#mobile-menu')).toBeVisible();
  expect(await page.locator('main').evaluate((m) => (m as HTMLElement).inert)).toBe(true);
  await page.keyboard.press('Escape');
  await expect(page.locator('#mobile-menu')).toHaveCount(0);
});

test('3D home scene mounts a canvas with an accessible description', async ({ page }) => {
  await page.goto('/en');
  const canvas = page.locator('.experience-canvas canvas');
  await expect(canvas).toHaveCount(1, { timeout: 30_000 });
  // R3F puts role/label on the canvas wrapper, which is what assistive tech reads.
  await expect(page.locator('.experience-canvas [role="img"]')).toHaveAttribute('aria-label', /honey pouring/);
  await expect(page.locator('.chapter h2')).toHaveCount(5); // every scene message is also in the HTML
});

test('product page: viewer has still-image fallback and enquiry basket persists', async ({ page }) => {
  await page.goto('/en/collection/ginger-honey-portion-packs');
  await page.getByRole('button', { name: 'Still view' }).click();
  await expect(page.locator('.viewer img')).toBeVisible();
  await page.getByRole('button', { name: 'Add to enquiry' }).click();
  await expect(page.getByRole('button', { name: 'In your enquiry' })).toBeVisible();
  await page.goto('/en/enquiry');
  await expect(page.locator('.line-item strong', { hasText: 'Ginger Honey Portion Packs' })).toBeVisible();
});

test('consolidated quotation request end-to-end', async ({ page }) => {
  await page.goto('/en/collection/lemon-honey-glass-jars-250-g');
  await page.getByRole('button', { name: 'Add to enquiry' }).click();
  await page.goto('/en/enquiry');
  await page.getByLabel('Quantity').fill('24');
  await page.getByLabel('Packaging preference').fill('Cases of 12');
  await page.getByRole('button', { name: 'Send enquiry' }).click();
  await expect(page.locator('.error-summary')).toBeFocused(); // validation summary receives focus
  await page.getByLabel('Full name').fill('E2E Tester');
  await page.getByLabel('Email').first().fill(`e2e-${Date.now()}@example.com`);
  await page.waitForTimeout(3200); // the spam guard rejects instant submissions
  await page.locator('#f-consent_contact').check();
  await page.getByRole('button', { name: 'Send enquiry' }).click();
  await expect(page.getByRole('status')).toContainText(/reference is HQ-/);
});

test('batch lookup shows a clear message for unknown batches', async ({ page }) => {
  await page.goto('/en/lab-reports');
  await page.getByLabel('Batch number').fill('NOPE-123');
  await page.getByRole('button', { name: 'Look up batch' }).click();
  await expect(page.getByText('No published batch matches')).toBeVisible();
});

test('support: open a request and track it with the code', async ({ page }) => {
  await page.goto('/en/support');
  await page.locator('#t-name').fill('E2E Support');
  await page.locator('#t-email').fill('e2e-support@example.com');
  await page.locator('#t-subject').fill('Question about honey sticks');
  await page.locator('#t-message').fill('How should the sticks be stored after opening?');
  await page.waitForTimeout(3200);
  await page.locator('#t-consent').check();
  await page.getByRole('button', { name: 'Open request' }).click();
  const text = await page.locator('.notice.success').innerText();
  const [, ref, code] = text.match(/(HS-[A-Z0-9-]+).*: (\S+)$/s) ?? [];
  expect(ref).toBeTruthy();
  await page.locator('#tr-ref').fill(ref);
  await page.locator('#tr-code').fill(code);
  await page.getByRole('button', { name: 'Check status' }).click();
  await expect(page.getByText('How should the sticks be stored')).toBeVisible();
});

test('security headers and robots in non-production', async ({ request }) => {
  const res = await request.get('/en');
  expect(res.headers()['content-security-policy']).toContain("frame-ancestors 'none'");
  expect(res.headers()['x-content-type-options']).toBe('nosniff');
  expect(await (await request.get('/robots.txt')).text()).toContain('Disallow: /');
});
