#!/usr/bin/env node
// Static GitHub Pages preview of the public site (owner request, 2026-12-05).
// Builds the real Next.js site with the Pages sub-path, runs it locally, saves every public page as static HTML and
// copies the built assets. Ordering, accounts, admin and forms are switched off; the cart page is a browser-only demo cart (lib/demo-cart.ts) in this build (lib/site-mode.ts).
// Needs the local API running (product data is read at build time).
//   node scripts/build-pages.mjs [--base /honeish-platform] [--out ../../dist-pages]
import { spawn, execFileSync } from 'node:child_process';
import { cpSync, mkdirSync, rmSync, writeFileSync, existsSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const arg = (k, d) => (process.argv.includes(k) ? process.argv[process.argv.indexOf(k) + 1] : d);
const BASE = arg('--base', '/honeish-platform');
const OUT = resolve(ROOT, arg('--out', '../../dist-pages'));
const PORT = 3100;
const ORIGIN = `http://127.0.0.1:${PORT}`;
const SKIP = /\/(checkout|account|enquiry|trace|admin)(\/|$)|[?#]/;
const env = { ...process.env, PAGES_BASE_PATH: BASE, NEXT_TELEMETRY_DISABLED: '1' };

console.log(`build → ${BASE}`);
execFileSync('npx', ['next', 'build'], { cwd: ROOT, env, stdio: 'inherit' });

const server = spawn('npx', ['next', 'start', '-p', String(PORT)], { cwd: ROOT, env, stdio: 'ignore', detached: true });
const stop = () => { try { process.kill(-server.pid); } catch { /* already stopped */ } };
process.on('exit', stop);
for (let i = 0; i < 60; i++) {
  try { if ((await fetch(`${ORIGIN}${BASE}/en`)).ok) break; } catch { /* starting */ }
  await new Promise((r) => setTimeout(r, 1000));
}

rmSync(OUT, { recursive: true, force: true });
mkdirSync(OUT, { recursive: true });
const seen = new Set();
const queue = [`${BASE}/en`]; // other locales are not published yet
let pages = 0;
while (queue.length) {
  const path = queue.shift().replace(/\/$/, '');
  if (seen.has(path) || SKIP.test(path) || !path.startsWith(BASE + '/')) continue;
  seen.add(path);
  const res = await fetch(ORIGIN + path, { redirect: 'manual' });
  if (res.status !== 200 || !(res.headers.get('content-type') ?? '').includes('text/html')) continue;
  const html = await res.text();
  const file = join(OUT, path.slice(BASE.length), 'index.html');
  mkdirSync(dirname(file), { recursive: true });
  writeFileSync(file, html);
  pages++;
  for (const m of html.matchAll(/href="([^"]+)"/g)) {
    const href = m[1].replace(/&amp;/g, '&');
    if (href.startsWith(BASE + '/') && !/\.(webp|png|jpg|svg|ico|css|js|json|xml|txt|woff2?)$/.test(href.split('?')[0])) queue.push(href.split('#')[0]);
  }
}
// not-found page and root redirect
const nf = await fetch(`${ORIGIN}${BASE}/en/__missing__`);
writeFileSync(join(OUT, '404.html'), await nf.text());
writeFileSync(join(OUT, 'index.html'),
  `<!doctype html><meta charset="utf-8"><title>HONEISH</title><meta name="robots" content="noindex">` +
  `<meta http-equiv="refresh" content="0; url=${BASE}/en/"><link rel="canonical" href="${BASE}/en/">` +
  `<a href="${BASE}/en/">HONEISH</a>`);
stop();

// built assets and public files
cpSync(join(ROOT, '.next-pages/static'), join(OUT, '_next/static'), { recursive: true });
cpSync(join(ROOT, 'public'), OUT, { recursive: true });
for (const f of ['icon.png', 'apple-icon.png']) if (existsSync(join(ROOT, 'app', f))) cpSync(join(ROOT, 'app', f), join(OUT, f));
writeFileSync(join(OUT, '.nojekyll'), ''); // keep the _next folder
console.log(`saved ${pages} pages to ${OUT}`);
process.exit(0);
