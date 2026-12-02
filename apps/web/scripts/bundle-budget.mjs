// Fails the build when the JavaScript shipped for the initial home page exceeds the budget (3D is lazy-loaded).
import { readFileSync, statSync } from 'node:fs';
import { gzipSync } from 'node:zlib';
import { join } from 'node:path';
const BUDGET_KB = Number(process.env.BUNDLE_BUDGET_KB ?? 260);
const html = readFileSync('.next/server/app/en.html', 'utf8');
const scripts = [...new Set([...html.matchAll(/\/_next\/static\/[^"']+\.js/g)].map((m) => m[0]))];
let total = 0;
for (const s of scripts) { const p = join('.next', s.replace('/_next/', '')); try { total += gzipSync(readFileSync(p)).length; } catch { /* ignore */ } }
const kb = Math.round(total / 1024);
console.log(`home first-load JS: ${kb} KB gzip across ${scripts.length} files (budget ${BUDGET_KB} KB)`);
if (kb > BUDGET_KB) process.exit(1);
void statSync;
