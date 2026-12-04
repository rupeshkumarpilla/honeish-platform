import type { Metadata, Viewport } from 'next';
import { Bodoni_Moda, Hanken_Grotesk, Inter_Tight } from 'next/font/google';
import { notFound } from 'next/navigation';
import type { ReactNode } from 'react';
import '../globals.css';
import { apiOr, EMPTY_SITE, SITE_URL, type Site } from '@/lib/api';
import { getMessages, isLocale, LOCALES } from '@/lib/i18n';
import { plain } from '@/lib/tokens';
import { EnquiryProvider } from '@/components/site/EnquiryContext';
import { SiteHeader } from '@/components/site/SiteHeader';
import { SmoothScroll } from '@/components/motion/SmoothScroll';
import { StaticNav } from '@/components/motion/StaticNav';
import { ShopProvider } from '@/components/shop/ShopContext';
import { SiteFooter } from '@/components/site/SiteFooter';
import { Analytics } from '@/components/site/Analytics';
import { STATIC_SITE } from '@/lib/site-mode';

const display = Bodoni_Moda({ subsets: ['latin'], variable: '--f-display', display: 'swap' });
// Only the headline face is preloaded; body text renders immediately in a metric-matched fallback.
const text = Hanken_Grotesk({ subsets: ['latin'], variable: '--f-text', display: 'swap', preload: false });
// Direction H: tight grotesk for the huge uppercase headlines (hero, flavour name).
const caps = Inter_Tight({ subsets: ['latin'], variable: '--f-caps', weight: ['500', '600'], display: 'swap' });

export const viewport: Viewport = { themeColor: '#E7E2D9', width: 'device-width', initialScale: 1 };

export async function generateMetadata({ params }: { params: Promise<{ locale: string }> }): Promise<Metadata> {
  const { locale } = await params;
  const m = await getMessages(locale);
  return {
    metadataBase: new URL(SITE_URL),
    title: { default: `HONEISH — ${plain(m.meta.tagline)}`, template: '%s | HONEISH' },
    description: m.meta.description,
    applicationName: 'HONEISH',
    openGraph: { siteName: 'HONEISH', type: 'website', locale },
    alternates: { languages: Object.fromEntries(LOCALES.map((l) => [l, `/${l}`])) },
  };
}

export function generateStaticParams() {
  return [{ locale: 'en' }];
}

export default async function LocaleLayout({ children, params }: { children: ReactNode; params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  if (!isLocale(locale)) notFound();
  const [m, site] = await Promise.all([getMessages(locale), apiOr<Site>('/site', EMPTY_SITE, { revalidate: 120 })]);
  const enabled = site.locales.map((l) => l.code);
  if (locale !== 'en' && !enabled.includes(locale)) notFound();
  const L = (p: string) => `/${locale}${p}`;
  const g = m.nav.groups;
  const groups = [
    { id: 'honey', label: g.honey.label, links: [
      { href: L('/collection'), label: m.nav.collection, note: g.honey.links.collection },
      { href: L('/flavours'), label: m.nav.flavours, note: g.honey.links.flavours },
      { href: L('/lab-reports'), label: m.nav.labReports, note: g.honey.links.labReports }] },
    { id: 'story', label: g.story.label, links: [
      { href: L('/story'), label: m.nav.story, note: g.story.links.story },
      { href: L('/journal'), label: m.nav.insights, note: g.story.links.insights },
      { href: L('/careers'), label: m.nav.careers, note: g.story.links.careers }] },
    { id: 'business', label: g.business.label, links: [
      { href: L('/b2b'), label: m.nav.b2b, note: g.business.links.b2b },
      ...(STATIC_SITE ? [] : [{ href: L('/enquiry'), label: m.common.requestQuote, note: g.business.links.enquiry }])] },
    { id: 'help', label: g.help.label, links: [
      { href: L('/support'), label: m.nav.support, note: g.help.links.support },
      { href: L('/contact'), label: m.nav.contact, note: g.help.links.contact }] },
  ];
  const orgLd = { '@context': 'https://schema.org', '@type': 'Organization', name: 'HONEISH', url: SITE_URL, logo: `${SITE_URL}/icon.png`,
    ...(site.contact.email ? { email: site.contact.email } : {}) };
  return (
    <html lang={locale} dir={site.locales.find((l) => l.code === locale)?.dir ?? 'ltr'} className={`${display.variable} ${text.variable} ${caps.variable}`}>
      <body>
        <SmoothScroll />
        <StaticNav />
        <a className="skip-link" href="#main">{m.nav.skip}</a>
        <EnquiryProvider><ShopProvider>
          {site.banners[0] && <div className="banner">{site.banners[0].href ? <a href={site.banners[0].href}>{site.banners[0].text}</a> : site.banners[0].text}</div>}
          <SiteHeader locale={locale} groups={groups} enquire={{ href: L('/enquiry'), label: m.nav.enquire }} locales={site.locales} t={{ menu: m.nav.menu, close: m.nav.close, enquiry: m.nav.enquiry, language: m.nav.language, primary: m.nav.primary }} />
          <main id="main" tabIndex={-1}>{children}</main>
          <SiteFooter locale={locale} m={m} site={site} />
        </ShopProvider></EnquiryProvider>
        <Analytics />
        <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(orgLd).replace(/</g, '\\u003c') }} />
      </body>
    </html>
  );
}
