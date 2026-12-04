import { createHash } from 'node:crypto';
import { readdirSync, statSync } from 'node:fs';
import path from 'node:path';
import type { NextConfig } from 'next';

const API = process.env.HONEISH_API_INTERNAL_URL ?? 'http://127.0.0.1:8000';
const isDev = process.env.NODE_ENV !== 'production';

// Version for /renders image URLs: changes whenever any render file changes (see lib/renders.ts).
function renderVersion(): string {
  const root = path.join(__dirname, 'public', 'renders');
  const h = createHash('sha1');
  const walk = (dir: string) => {
    for (const e of readdirSync(dir, { withFileTypes: true }).sort((a, b) => a.name.localeCompare(b.name))) {
      const f = path.join(dir, e.name);
      if (e.isDirectory()) walk(f);
      else { const st = statSync(f); h.update(`${path.relative(root, f)}:${st.size}:${st.mtimeMs}\n`); }
    }
  };
  try { walk(root); } catch { return ''; }
  return h.digest('hex').slice(0, 10);
}
const RENDER_VERSION = renderVersion();

// No third-party origins at all. Inline scripts are Next's own bootstrap; nothing else may execute.
const csp = [
  "default-src 'self'",
  `script-src 'self' 'unsafe-inline'${isDev ? " 'unsafe-eval'" : ''}`,
  "style-src 'self' 'unsafe-inline'",
  "img-src 'self' data: blob:",
  "font-src 'self'",
  "connect-src 'self'",
  "media-src 'self' blob:",
  "frame-src 'self'",
  "frame-ancestors 'none'",
  "base-uri 'self'",
  "form-action 'self'",
  "object-src 'none'",
].join('; ');

// GitHub Pages preview build (scripts/build-pages.mjs): served from a sub-path, static snapshot, separate build dir.
const PAGES_BASE = process.env.PAGES_BASE_PATH ?? '';

const config: NextConfig = {
  env: {
    NEXT_PUBLIC_RENDER_VERSION: RENDER_VERSION,
    NEXT_PUBLIC_BASE_PATH: PAGES_BASE,
    NEXT_PUBLIC_STATIC_SITE: PAGES_BASE ? '1' : '',
    NEXT_PUBLIC_CONTACT_EMAIL: process.env.NEXT_PUBLIC_CONTACT_EMAIL ?? '',
  },
  ...(PAGES_BASE ? { basePath: PAGES_BASE, distDir: '.next-pages' } : { output: 'standalone' as const }),
  poweredByHeader: false,
  reactStrictMode: true,
  images: { unoptimized: true },
  async redirects() {
    return [{ source: '/:locale(en|te|hi)/showroom', destination: '/:locale/flavours', permanent: true }];
  },
  async rewrites() {
    return [
      { source: '/api/v1/:path*', destination: `${API}/v1/:path*` },
      { source: '/media/:path*', destination: `${API}/media/:path*` },
    ];
  },
  async headers() {
    return [
      {
        source: '/:path*',
        headers: [
          { key: 'Content-Security-Policy', value: csp },
          { key: 'X-Content-Type-Options', value: 'nosniff' },
          { key: 'Referrer-Policy', value: 'strict-origin-when-cross-origin' },
          { key: 'Permissions-Policy', value: 'camera=(self), microphone=(), geolocation=(), payment=()' },
          { key: 'Cross-Origin-Opener-Policy', value: 'same-origin' },
          ...(isDev ? [] : [{ key: 'Strict-Transport-Security', value: 'max-age=31536000; includeSubDomains' }]),
        ],
      },
      { source: '/admin/:path*', headers: [{ key: 'X-Robots-Tag', value: 'noindex, nofollow' }, { key: 'Cache-Control', value: 'no-store' }] },
      // Renders are replaced in place while the packaging is still being designed: in development, browsers must
      // revalidate them on every load (otherwise a re-render stays invisible for a week); production keeps a long cache.
      { source: '/renders/:path*', headers: [{ key: 'Cache-Control', value: isDev ? 'no-store' : 'public, max-age=31536000, immutable' }] }, // URLs carry ?v=<render version>
    ];
  },
};

export default config;
