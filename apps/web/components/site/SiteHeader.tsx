'use client';
import Link from 'next/link';
import { usePathname, useRouter } from 'next/navigation';
import { useEffect, useRef, useState } from 'react';
import { Wordmark } from './Wordmark';
import { useEnquiry } from './EnquiryContext';

type NavItem = { href: string; label: string };
type Props = { locale: string; items: NavItem[]; t: { menu: string; close: string; enquiry: string; language: string; primary: string }; locales: { code: string; name: string }[] };

export function SiteHeader({ locale, items, t, locales }: Props) {
  const pathname = usePathname();
  const router = useRouter();
  const { lines } = useEnquiry();
  const [open, setOpen] = useState(false);
  const toggleRef = useRef<HTMLButtonElement>(null);
  const menuRef = useRef<HTMLDivElement>(null);
  // eslint-disable-next-line react-hooks/set-state-in-effect -- close the menu on navigation
  useEffect(() => setOpen(false), [pathname]);
  useEffect(() => {
    if (!open) return;
    document.documentElement.style.overflow = 'hidden';
    const behind = Array.from(document.querySelectorAll<HTMLElement>('main, footer.site-footer'));
    behind.forEach((el) => { el.inert = true; });
    menuRef.current?.querySelector('a')?.focus();
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') { setOpen(false); toggleRef.current?.focus(); } };
    document.addEventListener('keydown', onKey);
    return () => {
      document.documentElement.style.overflow = '';
      behind.forEach((el) => { el.inert = false; });
      document.removeEventListener('keydown', onKey);
    };
  }, [open]);
  const isCurrent = (href: string) => pathname === href || pathname.startsWith(href + '/');
  const switchLocale = (code: string) => {
    document.cookie = `honeish_locale=${code}; path=/; max-age=31536000; samesite=lax`;
    router.push(pathname.replace(/^\/[a-z]{2}(?=\/|$)/, `/${code}`));
  };
  return (
    <header className="site-header on-dark">
      <div className="wrap">
        <Link href={`/${locale}`} className="brand" aria-label="HONEISH home"><Wordmark /></Link>
        <nav className="nav-primary" aria-label={t.primary}>
          <ul>{items.map((i) => <li key={i.href}><Link href={i.href} aria-current={isCurrent(i.href) ? 'page' : undefined}>{i.label}</Link></li>)}</ul>
        </nav>
        <div className="header-tools">
          {locales.length > 1 && (
            <label><span className="visually-hidden">{t.language}</span>
              <select className="locale-select" value={locale} onChange={(e) => switchLocale(e.target.value)}>
                {locales.map((l) => <option key={l.code} value={l.code}>{l.name}</option>)}
              </select>
            </label>
          )}
          <Link className="icon-button" href={`/${locale}/enquiry`} aria-label={`${t.enquiry}: ${lines.length}`}>
            <svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true"><path d="M5 7h14l-1.3 12.1a2 2 0 0 1-2 1.9H8.3a2 2 0 0 1-2-1.9Z M9 7V5a3 3 0 0 1 6 0v2" fill="none" stroke="currentColor" strokeWidth="1.6" /></svg>
            <span className="badge" aria-hidden="true">{lines.length}</span>
          </Link>
          <button ref={toggleRef} type="button" className="icon-button menu-toggle" aria-expanded={open} aria-controls="mobile-menu" onClick={() => setOpen(!open)}>
            {open ? t.close : t.menu}
          </button>
        </div>
      </div>
      {open && (
        <div id="mobile-menu" className="mobile-menu" ref={menuRef}>
          <nav aria-label={t.primary}><ul>{items.map((i) => <li key={i.href}><Link href={i.href} aria-current={isCurrent(i.href) ? 'page' : undefined}>{i.label}</Link></li>)}</ul></nav>
        </div>
      )}
    </header>
  );
}
