// Optimises Blender exports for the web: weld, simplify (hero LOD keeps detail), meshopt compression.
// Usage: npm run models:optimize   (reads ../../assets/3d/export, writes public/models)
import { execFileSync } from 'node:child_process';
import { readdirSync, statSync, mkdirSync } from 'node:fs';
import { join, resolve } from 'node:path';
const src = resolve('../../assets/3d/export');
const out = resolve('public/models');
mkdirSync(out, { recursive: true });
const cli = resolve('node_modules/.bin/gltf-transform');
for (const f of readdirSync(src).filter((n) => n.endsWith('.glb'))) {
  const lite = f.includes('-lite');
  const args = ['optimize', join(src, f), join(out, f), '--compress', 'meshopt', '--texture-compress', 'webp', '--weld', 'true',
    '--simplify', lite ? 'true' : 'false', '--instance', 'false', '--join', 'false', '--flatten', 'false', '--palette', 'false'];
  execFileSync(cli, args, { stdio: 'pipe' });
  console.log(`${f}: ${(statSync(join(src, f)).size / 1024).toFixed(0)} KB -> ${(statSync(join(out, f)).size / 1024).toFixed(0)} KB`);
}
