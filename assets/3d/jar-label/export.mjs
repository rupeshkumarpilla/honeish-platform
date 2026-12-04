// Export the jar label layers: node export.mjs  (run from apps/web so Playwright resolves)
import { chromium } from 'playwright';
import { pathToFileURL } from 'node:url';
import path from 'node:path';
const dir = path.dirname(new URL(import.meta.url).pathname);
const F = [['original', 'Original', '#C99536'], ['ginger', 'Ginger', '#B96B43'], ['lemon', 'Lemon', '#D3B84F'], ['cinnamon', 'Cinnamon', '#965C47'], ['cardamom', 'Cardamom', '#7E8A5A']];
const b = await chromium.launch(); const pg = await b.newPage({ viewport: { width: 4096, height: 1000 } });
const shot = async (q, out) => {
  await pg.goto(pathToFileURL(path.join(dir, 'label.html')).href + q); await pg.waitForSelector('body[data-ready]');
  await pg.locator('#s').screenshot({ path: path.join(dir, 'tex', out), omitBackground: true }); console.log(out);
};
await shot('?layer=foil', 'foil.png');
for (const [k, n, c] of F) await shot(`?layer=ink&flavour=${n}&accent=${encodeURIComponent(c)}`, `ink-${k}.png`);
await b.close();
