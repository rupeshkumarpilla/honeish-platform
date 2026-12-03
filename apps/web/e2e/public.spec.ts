import AxeBuilder from '@axe-core/playwright';
import { expect, test } from '@playwright/test';

const PAGES = ['/en', '/en/story', '/en/collection', '/en/flavours', '/en/collection/original-honey-glass-jars-500-g', '/en/lab-reports',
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

test('desktop navigation: four grouped menus on one line, keyboard and Escape work @desktop-only', async ({ page }) => {
  await page.goto('/en');
  const triggers = page.locator('.nav-trigger');
  await expect(triggers).toHaveCount(4);
  const boxes = await triggers.evaluateAll((els) => els.map((e) => e.getBoundingClientRect()).map((r) => ({ top: Math.round(r.top), h: r.height })));
  expect(new Set(boxes.map((b) => b.top)).size).toBe(1);
  expect(Math.max(...boxes.map((b) => b.h))).toBeLessThan(48);
  await page.getByRole('button', { name: 'Honey' }).click();
  await expect(page.locator('#panel-honey').getByRole('link', { name: /Flavour Discovery/ })).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(page.locator('#panel-honey')).toBeHidden();
  await expect(page.getByRole('button', { name: 'Honey' })).toBeFocused();
  await page.getByRole('button', { name: 'For Business' }).click();
  await page.locator('#panel-business').getByRole('link', { name: /B2B & Wholesale/ }).click();
  await expect(page).toHaveURL(/\/en\/b2b$/);
  await expect(page.getByRole('link', { name: 'Enquire', exact: true })).toBeVisible();
});

test('legacy site URLs redirect permanently to their new pages', async ({ page }) => {
  for (const [from, to] of [['/Website-for-testing-/products/glass-jars/original-honey/1-litre/', '/en/collection/original-honey-glass-jars-1-l'],
    ['/Website-for-testing-/about/', '/en/story'], ['/Website-for-testing-/products/honey-sticks/ginger-honey/', '/en/collection/ginger-honey-honey-sticks']]) {
    const res = await page.goto(from);
    expect(res?.status()).toBe(200);
    expect(new URL(page.url()).pathname).toBe(to);
    expect(res?.request().redirectedFrom()).not.toBeNull(); // reached via redirect (Next trims the slash, then the legacy map; both 308)
  }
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

test('home: SnapCard hero, then a scroll film from pre-rendered images (no WebGL); old showroom URL redirects', async ({ page }) => {
  await page.goto('/en');
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('Honey that opens with a snap.');
  const hero = page.locator('.snap-stage img');
  await expect.poll(() => hero.evaluate((img: HTMLImageElement) => img.complete && img.naturalWidth > 0)).toBe(true);
  await expect(page.locator('.snap-hero').getByRole('link', { name: /Explore SnapCard/ })).toHaveAttribute('href', '/en/collection?format=snapcard');
  await expect(page.locator('.snap-hero').getByRole('link', { name: /Order for your business/ })).toHaveAttribute('href', '/en/b2b');
  expect(await page.locator('canvas').evaluateAll((cs) => cs.every((c) => !(c as HTMLCanvasElement).getContext('webgl2') && !(c as HTMLCanvasElement).getContext('webgl')))).toBe(true);
  await expect(page.locator('.film-chapter h2')).toHaveCount(6); // every film message is also real text
  // the break sequence frames are requested once the film is near
  await page.evaluate(() => scrollTo(0, innerHeight * 1.2));
  await expect.poll(() => page.evaluate(() => performance.getEntriesByType('resource').filter((e) => /\/renders\/site\/snap\/snapcard-snap-\d+\.webp/.test(e.name)).length), { timeout: 15_000 }).toBeGreaterThan(20);
  await page.evaluate(() => scrollTo(0, innerHeight * 3.6));
  await expect.poll(async () => Number(await page.locator('.film-stage').evaluate((e) => getComputedStyle(e).getPropertyValue('--p')))).toBeGreaterThan(2);
  await page.goto('/en/showroom');
  await expect(page).toHaveURL(/\/en\/flavours$/);
});

test('SnapCard: menu link, catalogue filter, product turntable, statement and counter band', async ({ page, isMobile }) => {
  await page.goto('/en');
  if (isMobile) await page.getByRole('button', { name: 'Menu' }).click();
  else await page.getByRole('button', { name: /Honey/ }).first().click();
  await page.getByRole('link', { name: /SnapCard/ }).first().click();
  await expect(page).toHaveURL(/format=snapcard/);
  await expect(page.locator('.product-tile')).toHaveCount(5);
  await page.locator('.product-tile a').first().click();
  await expect(page.locator('.turntable')).toHaveAttribute('aria-label', /view 2 of 16/);
  await expect(page.getByText('15 × 12 g snap-open portions').first()).toBeVisible();
  await page.goto('/en');
  const st = page.locator('.statement');
  await st.scrollIntoViewIfNeeded();
  await page.evaluate(() => scrollBy(0, innerHeight * 0.3));
  await expect.poll(() => page.locator('.statement span.on').count()).toBeGreaterThan(0);
  const dev = page.locator('.counter-band img.develop');
  await dev.scrollIntoViewIfNeeded();
  await expect(dev).toHaveClass(/\bin\b/);
});

test('reduced motion: statement fully inked, counter image developed, hero static @desktop-only', async ({ browser }) => {
  const ctx = await browser.newContext({ reducedMotion: 'reduce' });
  const page = await ctx.newPage();
  await page.goto('/en');
  await page.locator('.statement').scrollIntoViewIfNeeded();
  await expect.poll(() => page.locator('.statement span.on').count()).toBe(10);
  await page.locator('.counter-band img').scrollIntoViewIfNeeded();
  await expect(page.locator('.counter-band img')).toHaveClass(/\bin\b/);
  await ctx.close();
});

test('product page: image turntable turns by button and keyboard; enquiry basket persists', async ({ page }) => {
  await page.goto('/en/collection/ginger-honey-portion-packs');
  const view = page.locator('.turntable');
  await expect(view).toHaveAttribute('aria-label', /view 2 of 16/);
  await page.getByRole('button', { name: 'Turn right' }).click();
  await expect(view).toHaveAttribute('aria-label', /view 3 of 16/);
  await view.focus();
  await page.keyboard.press('ArrowLeft');
  await expect(view).toHaveAttribute('aria-label', /view 2 of 16/);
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

test('flavour discovery: arrow keys switch flavours and Ask prefills the contact subject', async ({ page }) => {
  await page.goto('/en/flavours');
  await page.getByRole('radio', { name: 'Original' }).focus();
  await page.keyboard.press('ArrowRight');
  await expect(page.getByRole('radio', { name: 'Ginger' })).toHaveAttribute('aria-checked', 'true');
  await expect(page.getByText('Proposed — not yet available').first()).toBeVisible();
  await page.getByRole('link', { name: 'Ask about Ginger' }).click();
  await expect(page.locator('#f-subject')).toHaveValue('Ginger');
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
