import { expect, test, type Page } from '@playwright/test';

// Regression for the honeycomb/scroll bug (docs/VISUAL_MOTION_AUDIT.md): the film section used to show two grids
// moving at different speeds, and the sticky grid layer exposed an uncovered strip at the bottom of the viewport.
const SHOTS = process.env.E2E_SHOTS;
const VIEWPORTS = [{ name: 'desktop', width: 1440, height: 900 }, { name: 'tablet', width: 820, height: 1180 }, { name: 'phone', width: 390, height: 844 }];

async function probe(page: Page) {
  return page.evaluate(() => {
    const stage = document.querySelector('.film-stage')!.getBoundingClientRect();
    const comb = document.querySelector('.film-comb')!.getBoundingClientRect();
    const film = getComputedStyle(document.querySelector('.film')!);
    return { coverTop: stage.top - comb.top, coverBottom: comb.bottom - stage.bottom, filmGrid: film.backgroundImage,
      overflowX: document.documentElement.scrollWidth - innerWidth, bodySize: getComputedStyle(document.body).backgroundSize };
  });
}

for (const vp of VIEWPORTS) {
  test(`honeycomb stays single, covered and undistorted while scrolling (${vp.name}) @desktop-only`, async ({ browser }) => {
    const ctx = await browser.newContext({ viewport: { width: vp.width, height: vp.height } });
    const page = await ctx.newPage();
    await page.goto('/en');
    const total = await page.evaluate(() => document.querySelector('.film')!.getBoundingClientRect().height);
    const sizes = new Set<string>();
    for (let y = 0; y <= total; y += Math.round(vp.height * 0.6)) {
      await page.evaluate((v) => scrollTo(0, v), y);
      await page.waitForTimeout(450); // let the eased playhead settle
      const p = await probe(page);
      expect(p.filmGrid, 'film section must not paint its own grid under the sticky layer').toBe('none');
      expect(p.coverTop, `grid layer covers stage top at y=${y}`).toBeGreaterThanOrEqual(0);
      expect(p.coverBottom, `grid layer covers stage bottom at y=${y}`).toBeGreaterThanOrEqual(0);
      expect(p.overflowX, 'no horizontal scrolling').toBeLessThanOrEqual(0);
      sizes.add(p.bodySize);
    }
    expect([...sizes], 'tile size never changes').toHaveLength(1);
    if (SHOTS) {
      for (const y of [0, Math.round(total * 0.5), Math.round(total - vp.height * 0.6)]) {
        await page.evaluate((v) => scrollTo(0, v), y); await page.waitForTimeout(500);
        await page.screenshot({ path: `${SHOTS}/after-home-${vp.name}-${y}.png` });
      }
    }
    await ctx.close();
  });
}

test('reduced motion: decorative layers do not move @desktop-only', async ({ browser }) => {
  const ctx = await browser.newContext({ reducedMotion: 'reduce', viewport: { width: 1280, height: 800 } });
  const page = await ctx.newPage();
  await page.goto('/en');
  await page.evaluate(() => scrollTo(0, 2000));
  await page.waitForTimeout(400);
  const t = await page.evaluate(() => getComputedStyle(document.querySelector('.film-comb')!).transform);
  expect(t).toBe('none');
  expect(await page.locator('.film-hex').count()).toBe(0); // floating hexagons were removed after visual review
  await ctx.close();
});

test('long pages keep one grid tile and no horizontal scroll @desktop-only', async ({ page }) => {
  for (const path of ['/en/collection', '/en/story', '/en/flavours', '/en/cart']) {
    await page.goto(path);
    await page.evaluate(() => scrollTo(0, document.body.scrollHeight));
    const r = await page.evaluate(() => ({ size: getComputedStyle(document.body).backgroundSize, ox: document.documentElement.scrollWidth - innerWidth }));
    expect(r.size).toBe('41.57px 72px');
    expect(r.ox).toBeLessThanOrEqual(0);
  }
});
