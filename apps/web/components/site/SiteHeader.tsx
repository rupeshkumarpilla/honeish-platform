'use client';
import Link from 'next/link';
import { usePathname, useRouter } from 'next/navigation';
import { useEffect, useRef, useState } from 'react';
import { Wordmark } from './Wordmark';
import { useEnquiry } from './EnquiryContext';
import { useShop } from '../shop/ShopContext';
import { Icon } from '../icons/Icon';
import { plain } from '@/lib/tokens';
import { Txt } from '@/components/site/Txt';
import { STATIC_SITE } from '@/lib/site-mode';
import { demoCount, useDemo } from '@/lib/demo-cart';

export type NavGroup = { id: string; label: string; links: { href: string; label: string; note: string }[] };
type Props = { locale: string; groups: NavGroup[]; enquire: { href: string; label: string };
  t: { menu: string; close: string; enquiry: string; language: string; primary: string }; locales: { code: string; name: string }[] };

/** Four grouped menus plus one enquiry action. Menus are disclosure buttons (click, Enter/Space, Escape, outside click). */
export function SiteHeader({ locale, groups, enquire, t, locales }: Props) {
  const pathname = usePathname();
  const router = useRouter();
  const { lines } = useEnquiry();
  const shop = useShop();
  const demoCart = demoCount(useDemo()); // static preview only
  const [open, setOpen] = useState(false);          // mobile menu
  const [panel, setPanel] = useState<string | null>(null); // desktop group
  const toggleRef = useRef<HTMLButtonElement>(null);
  const menuRef = useRef<HTMLDivElement>(null);
  const navRef = useRef<HTMLElement>(null);

  // eslint-disable-next-line react-hooks/set-state-in-effect -- close menus on navigation
  useEffect(() => { setOpen(false); setPanel(null); }, [pathname]);
  useEffect(() => {
    if (!panel) return;
    const onDown = (e: PointerEvent) => { if (!navRef.current?.contains(e.target as Node)) setPanel(null); };
    const onKey = (e: KeyboardEvent) => {
      if (e.key !== 'Escape') return;
      const btn = navRef.current?.querySelector<HTMLButtonElement>(`[data-group="${panel}"]`);
      setPanel(null); btn?.focus();
    };
    document.addEventListener('pointerdown', onDown);
    document.addEventListener('keydown', onKey);
    return () => { document.removeEventListener('pointerdown', onDown); document.removeEventListener('keydown', onKey); };
  }, [panel]);
  useEffect(() => {
    if (!open) return;
    document.documentElement.style.overflow = 'hidden';
    const behind = Array.from(document.querySelectorAll<HTMLElement>('main, footer.site-footer'));
    behind.forEach((el) => { el.inert = true; });
    menuRef.current?.querySelector('a')?.focus();
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') { setOpen(false); toggleRef.current?.focus(); } };
    document.addEventListener('keydown', onKey);
    return () => { document.documentElement.style.overflow = ''; behind.forEach((el) => { el.inert = false; }); document.removeEventListener('keydown', onKey); };
  }, [open]);

  const isCurrent = (href: string) => pathname === href || pathname.startsWith(href + '/');
  const groupCurrent = (g: NavGroup) => g.links.some((l) => isCurrent(l.href));
  const switchLocale = (code: string) => {
    document.cookie = `honeish_locale=${code}; path=/; max-age=31536000; samesite=lax`;
    router.push(pathname.replace(/^\/[a-z]{2}(?=\/|$)/, `/${code}`));
  };
  const count = lines.length;

  return (
    <header className="site-header">
      <div className="wrap">
        <Link href={`/${locale}`} className="brand" aria-label="HONEISH home"><Wordmark /></Link>
        <nav className="nav-primary" aria-label={t.primary} ref={navRef}>
          <ul>
            {groups.map((g) => (
              <li key={g.id} className="nav-group">
                <button type="button" className="nav-trigger" data-group={g.id} aria-expanded={panel === g.id} aria-controls={`panel-${g.id}`}
                  data-current={groupCurrent(g) || undefined} onClick={() => setPanel(panel === g.id ? null : g.id)}>
                  <Txt>{g.label}</Txt><svg width="10" height="10" viewBox="0 0 10 10" aria-hidden="true"><path d="M2 3.5 5 6.5 8 3.5" fill="none" stroke="currentColor" strokeWidth="1.4" /></svg>
                </button>
                <div id={`panel-${g.id}`} className="nav-panel" hidden={panel !== g.id}>
                  <ul>{g.links.map((l) => (
                    <li key={l.href}><Link href={l.href} aria-current={isCurrent(l.href) ? 'page' : undefined}><span className="nav-link-label">{l.label}</span><span className="nav-link-note">{l.note}</span></Link></li>
                  ))}</ul>
                </div>
              </li>
            ))}
          </ul>
        </nav>
        <div className="header-tools">
          {locales.length > 1 && (
            <label className="locale-wrap"><span className="visually-hidden">{t.language}</span>
              <select className="locale-select" value={locale} onChange={(e) => switchLocale(e.target.value)}>
                {locales.map((l) => <option key={l.code} value={l.code}>{l.name}</option>)}
              </select>
            </label>
          )}
          {shop.enabled && <>
            <Link className="icon-link" href={`/${locale}/account`} aria-label={shop.me ? `Your account (${shop.me.name})` : 'Sign in or create an account'}><Icon name="users" /><span className="icon-link-label">{shop.me ? 'Account' : 'Sign in'}</span></Link>
            <Link className="icon-link" href={`/${locale}/cart`} aria-label={`Cart, ${shop.cartCount} item${shop.cartCount === 1 ? '' : 's'}`}><Icon name="basket" />{shop.cartCount > 0 && <span className="badge" aria-hidden="true">{shop.cartCount}</span>}</Link>
          </>}
          {STATIC_SITE && <Link className="icon-link" href={`/${locale}/cart`} aria-label={`Cart, ${demoCart} item${demoCart === 1 ? '' : 's'}`}><Icon name="basket" />{demoCart > 0 && <span className="badge" aria-hidden="true">{demoCart}</span>}</Link>}
          {!STATIC_SITE && <Link className="enquire-cta" href={enquire.href} aria-label={count ? `${plain(enquire.label)}, ${t.enquiry}: ${count}` : plain(enquire.label)}>
            <Txt>{enquire.label}</Txt>{count > 0 && <span className="badge" aria-hidden="true">{count}</span>}
          </Link>}
          <button ref={toggleRef} type="button" className="icon-button menu-toggle" aria-expanded={open} aria-controls="mobile-menu" onClick={() => setOpen(!open)}>
            {open ? t.close : t.menu}
          </button>
        </div>
      </div>
      {open && (
        <div id="mobile-menu" className="mobile-menu" ref={menuRef}>
          <nav aria-label={t.primary}>
            {groups.map((g) => (
              <section key={g.id} aria-labelledby={`m-${g.id}`}>
                <h2 id={`m-${g.id}`} className="mobile-group"><Txt>{g.label}</Txt></h2>
                <ul>{g.links.map((l) => <li key={l.href}><Link href={l.href} aria-current={isCurrent(l.href) ? 'page' : undefined}><Txt>{l.label}</Txt></Link></li>)}</ul>
              </section>
            ))}
            {!STATIC_SITE && <p className="mobile-enquire"><Link href={enquire.href}><Txt>{enquire.label}</Txt>{count > 0 && <> ({count})</>}</Link></p>}
          </nav>
        </div>
      )}
    </header>
  );
}
