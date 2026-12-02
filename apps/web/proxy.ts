import { NextResponse, type NextRequest } from 'next/server';
import { DEFAULT_LOCALE, isLocale } from '@/lib/i18n';
import { legacyRedirect } from '@/lib/legacy';

// Locale-prefixed public URLs (/en/...). Printed QR codes use /trace/<token>, which must keep working forever.
export function proxy(req: NextRequest) {
  const { pathname, search } = req.nextUrl;
  const first = pathname.split('/')[1] ?? '';
  if (isLocale(first)) return NextResponse.next();
  const preferred = req.cookies.get('honeish_locale')?.value;
  const locale = preferred && isLocale(preferred) ? preferred : DEFAULT_LOCALE;
  const legacy = legacyRedirect(pathname, locale);
  if (legacy) return NextResponse.redirect(new URL(legacy, req.url), 308); // old site URLs, permanently
  const url = req.nextUrl.clone();
  url.pathname = `/${locale}${pathname === '/' ? '' : pathname}`;
  url.search = search;
  return NextResponse.redirect(url, pathname.startsWith('/trace/') ? 302 : 308);
}

export const config = {
  matcher: ['/((?!api|media|admin|_next|renders|fonts|favicon.ico|icon|apple-icon|robots.txt|sitemap.xml|manifest.webmanifest|.*\\..*).*)'],
};
