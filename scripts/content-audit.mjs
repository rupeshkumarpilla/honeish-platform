#!/usr/bin/env node
// HONEISH content audit: lists every UI string in apps/web/messages/en.json with length/voice flags for the
// content-editor agent (rules: .claude/skills/honeish-content-voice/SKILL.md). Read-only.
// Usage: node scripts/content-audit.mjs [--only <key prefix>] [--json] [--all]
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

const args = process.argv.slice(2);
const only = args.includes('--only') ? args[args.indexOf('--only') + 1] : '';
const file = fileURLToPath(new URL('../apps/web/messages/en.json', import.meta.url));
const data = JSON.parse(readFileSync(file, 'utf8'));

const FILLER = ['curated', 'elevate', 'artisanal', 'journey', 'indulge', 'unleash', 'bespoke', 'premium experience',
  'crafted with love', 'nestled', 'delve', 'embark', 'seamless', 'world-class', 'game-changer', 'utilise', 'leverage',
  'in order to', 'thoughtfully', 'considered', 'conviction', 'endeavour', 'furthermore', 'moreover', 'whilst'];

const out = [];
(function walk(o, path) {
  if (typeof o === 'string') return out.push([path, o]);
  if (Array.isArray(o)) return o.forEach((v, i) => walk(v, `${path}[${i}]`));
  if (o && typeof o === 'object') for (const [k, v] of Object.entries(o)) walk(v, path ? `${path}.${k}` : k);
})(data, '');

const kind = (key) => {
  const k = key.toLowerCase().split('.').pop().replace(/\[\d+\]$/, '');
  if (/^(title|heading|h1|name|compare)$/.test(k)) return 'heading';
  if (/(lede|intro|lead|statement|subtitle)/.test(k)) return 'lede';
  if (/(cta|button|label|link|action|submit|explore|browse)/.test(k)) return 'button';
  if (/(description|meta)/.test(k)) return 'meta';
  return 'body';
};
const BUDGET = { heading: 8, lede: 25, button: 4, meta: 30, body: 45 };

const rows = out.filter(([k]) => !only || k.startsWith(only)).map(([key, text]) => {
  const clean = text.replace(/:[a-z][a-z-]*:/g, '').replace(/\{[a-z]+\}/g, 'X').trim();
  const words = clean ? clean.split(/\s+/).length : 0;
  const sentences = clean.split(/(?<=[.!?])\s+/).filter(Boolean);
  const longest = Math.max(0, ...sentences.map((s) => s.split(/\s+/).length));
  const k = kind(key);
  const flags = [];
  if (words > BUDGET[k]) flags.push(`${k} ${words}w > ${BUDGET[k]}`);
  if (longest > 18 && k !== 'heading') flags.push(`sentence ${longest}w > 18`);
  const lower = clean.toLowerCase();
  for (const f of FILLER) if (lower.includes(f)) flags.push(`filler "${f}"`);
  if ((clean.match(/—/g) || []).length > 1) flags.push('many dashes');
  if (/\b(is|are|was|were|be|been) [a-z]+ed\b/i.test(clean)) flags.push('passive?');
  return { key, kind: k, words, longest, flags, text };
});

if (args.includes('--json')) { console.log(JSON.stringify(rows, null, 1)); process.exit(0); }
const show = args.includes('--all') ? rows : rows.filter((r) => r.flags.length);
const total = rows.reduce((s, r) => s + r.words, 0);
console.log(`HONEISH content audit — ${rows.length} strings, ${total} words${only ? ` (prefix "${only}")` : ''}; ${rows.filter((r) => r.flags.length).length} flagged\n`);
for (const r of show) console.log(`${r.key}  [${r.kind}, ${r.words}w]  ${r.flags.join('; ') || 'ok'}\n  "${r.text}"\n`);
