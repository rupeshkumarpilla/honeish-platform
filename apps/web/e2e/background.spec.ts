import { expect, test } from '@playwright/test';

// Direction H ground (docs/DESIGN_SYSTEM.md): one flat stone colour, no texture or honeycomb layers, decorative bees
// that never cause horizontal scrolling and stay still under reduced motion, and no icon tokens leaking as text.
const SHOTS = process.env.E2E_SHOTS;
const VIEWPORTS = [{ name: 'desktop', width: 1440, height: 900 }, { name: 'tablet', width: 820, height: 1180 }, { name: 'phone', width: 390, height: 844 }];
const STONE = 'rgb(231, 226, 217)';

for (const vp of VIEWPORTS) {
  test(`stone ground, no sideways scroll while the bees drift (${vp.name}) @desktop-only`, async ({ browser }) => {
    const ctx = await browser.newContext({ viewport: { width: vp.width, height: vp.height } });
    const page = await ctx.newPage();
    await page.goto('/en');
    const total = await page.evaluate(() => document.body.scrollHeight);
    for (let y = 0; y <= total; y += Math.round(vp.height * 0.8)) {
      await page.evaluate((v) => scrollTo(0, v), y);
      await page.waitForTimeout(120);
      const p = await page.evaluate(() => ({ ox: document.documentElement.scrollWidth - innerWidth,
        bg: getComputedStyle(document.body).backgroundColor, img: getComputedStyle(document.body).backgroundImage }));
      expect(p.ox, `no horizontal scrolling at y=${y}`).toBeLessThanOrEqual(0);
      expect(p.bg).toBe(STONE);
      expect(p.img).toBe('none');
    }
    if (SHOTS) await page.screenshot({ path: `${SHOTS}/after-home-${vp.name}.png`, fullPage: true });
    await ctx.close();
  });
}

test('reduced motion: bees stay still, no honeycomb layers @desktop-only', async ({ browser }) => {
  const ctx = await browser.newContext({ reducedMotion: 'reduce', viewport: { width: 1280, height: 800 } });
  const page = await ctx.newPage();
  await page.goto('/en');
  await page.evaluate(() => scrollTo(0, 400));
  await page.waitForTimeout(300);
  expect(await page.locator('.h-bees').evaluate((el) => (el as HTMLElement).style.getPropertyValue('--scroll'))).toBe('');
  expect(await page.locator('.film-comb, .film-hex').count()).toBe(0);
  await ctx.close();
});

test('long pages keep the stone ground, show no raw icon tokens and no horizontal scroll @desktop-only', async ({ page }) => {
  for (const path of ['/en/collection', '/en/story', '/en/flavours', '/en/b2b', '/en/cart']) {
    await page.goto(path);
    await page.evaluate(() => scrollTo(0, document.body.scrollHeight));
    const r = await page.evaluate(() => ({ bg: getComputedStyle(document.body).backgroundColor, ox: document.documentElement.scrollWidth - innerWidth,
      tokens: document.body.innerText.match(/:[a-z][a-z-]*:/g) }));
    expect(r.bg).toBe(STONE);
    expect(r.ox).toBeLessThanOrEqual(0);
    expect(r.tokens, `raw icon tokens on ${path}`).toBeNull();
  }
});
