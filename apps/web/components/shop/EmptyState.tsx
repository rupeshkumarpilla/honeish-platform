'use client';
/** Shared empty state for cart, checkout and account lists (spec: ~/.claude/design/tests/2026-12-03-empty-cart/ui-spec.md).
 *  One centred column: brand icon in a hex outline, heading, one plain sentence, primary action, optional flavour links
 *  from the live catalogue and a wishlist link for signed-in customers. It is a polite live region; when it replaces
 *  content the user just removed, focus moves to its heading so keyboard and screen-reader users are not stranded. */
import Link from 'next/link';
import { useEffect, useRef, useState } from 'react';
import { Icon } from '@/components/icons/Icon';
import { track } from '@/lib/client';
import { useShop } from './ShopContext';

type Flavour = { slug: string; name: string };
let flavourCache: Promise<Flavour[]> | null = null;
function loadFlavours(locale: string): Promise<Flavour[]> {
  // one small request per page load; failures resolve to [] and the block is simply omitted
  flavourCache ??= fetch(`/api/v1/public/products?locale=${encodeURIComponent(locale)}`)
    .then((r) => (r.ok ? r.json() : { items: [] }))
    .then((d: { items: { flavour: { slug: string; name: string } }[] }) => [...new Map(d.items.map((p) => [p.flavour.slug, { slug: p.flavour.slug, name: p.flavour.name }])).values()])
    .catch(() => []);
  return flavourCache;
}

type Props = {
  locale: string; title: string; text: string; icon?: string; where: string;
  action?: { label: string; href: string }; level?: 2 | 3; flavours?: boolean; wishlist?: boolean;
  /** true when the state replaced items the user just removed: no entrance motion, focus the heading */
  justEmptied?: boolean;
};

export function EmptyState({ locale, title, text, icon = 'basket', where, action, level = 2, flavours = false, wishlist = false, justEmptied = false }: Props) {
  const { me } = useShop();
  const heading = useRef<HTMLHeadingElement>(null);
  const [list, setList] = useState<Flavour[]>([]);
  useEffect(() => { if (flavours) loadFlavours(locale).then(setList); }, [flavours, locale]);
  useEffect(() => { if (justEmptied) heading.current?.focus(); }, [justEmptied]);
  const H = level === 2 ? 'h2' : 'h3';
  const click = (target: string) => () => track('empty_state_click', { where, target });
  return (
    <section className={`empty-state${justEmptied ? '' : ' enter'}`} role="status" aria-live="polite" aria-labelledby={`es-${where}`}>
      <span className="es-mark" aria-hidden="true"><Icon name="hex" className="es-hex" /><Icon name={icon} className="es-icon" /></span>
      <H id={`es-${where}`} ref={heading} tabIndex={-1}>{title}</H>
      <p className="es-text">{text}</p>
      {action && <Link className="button es-cta" href={action.href} onClick={click('primary')}>{action.label}</Link>}
      {flavours && list.length > 0 && <nav className="es-links" aria-label="Shop by flavour">
        <p className="es-label">Or pick a flavour</p>
        <ul>{list.map((f) => <li key={f.slug}><Link href={`/${locale}/collection?flavour=${encodeURIComponent(f.slug)}`} onClick={click(`flavour:${f.slug}`)}>{f.name}</Link></li>)}</ul>
      </nav>}
      {wishlist && me && <p className="es-secondary"><Link href={`/${locale}/account?tab=wishlist`} onClick={click('wishlist')}>Your wishlist</Link></p>}
    </section>
  );
}
