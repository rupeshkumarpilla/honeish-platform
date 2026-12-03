// Renders the original HONEISH SnapCard artwork (HTML) to PNG textures for Blender. Flavour tones = existing render palette.
import { chromium } from '@playwright/test';
const TONES = { original: '#E5AD32', ginger: '#C9692E', lemon: '#F1D66A', cinnamon: '#9A5A3C', cardamom: '#8FA36A' };
const NAMES = { original: 'Original', ginger: 'Ginger', lemon: 'Lemon', cinnamon: 'Cinnamon', cardamom: 'Cardamom' };
const out = new URL('./tex/', import.meta.url).pathname;
const b = await chromium.launch(); const p = await b.newPage({ deviceScaleFactor: 1 });
await p.goto(new URL('./labels.html', import.meta.url).href); await p.evaluate(() => document.fonts.ready);
for (const [k, tone] of Object.entries(TONES)) {
  await p.evaluate(([t, n]) => { document.documentElement.style.setProperty('--tone', t); document.getElementById('fl').textContent = n; }, [tone, NAMES[k]]);
  await p.locator('#front').screenshot({ path: `${out}sachet-${k}.png`, omitBackground: true });
  await p.locator('#back').screenshot({ path: `${out}sachet-back-${k}.png`, omitBackground: true });
}
await p.evaluate(() => document.documentElement.style.setProperty('--tone', '#E9A23B'));
await p.locator('#boxf').screenshot({ path: `${out}box-front.png` });
await p.locator('#boxs').screenshot({ path: `${out}box-side.png` });
await b.close(); console.log('labels done');
