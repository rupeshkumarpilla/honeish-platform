import type { NextConfig } from 'next';

const API = process.env.HONEISH_API_INTERNAL_URL ?? 'http://127.0.0.1:8000';
const isDev = process.env.NODE_ENV !== 'production';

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

const config: NextConfig = {
  output: 'standalone',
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
      { source: '/renders/:path*', headers: [{ key: 'Cache-Control', value: isDev ? 'no-cache' : 'public, max-age=604800, stale-while-revalidate=86400' }] },
    ];
  },
};

export default config;
