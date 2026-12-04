'use client';
import Link from 'next/link';
import { useState } from 'react';
import { renderKey, stillOf, type ModelKey } from '@/lib/catalogue';
import { flavourIcon } from '@/lib/tokens';
import { Txt } from '@/components/site/Txt';
import { Icon } from '@/components/icons/Icon';

type Flavour = { slug: string; name: string; accent: string };
type T = { choose: string; formats: string; status: string; ask: string; seeProducts: string };
const FORMATS: { model: ModelKey; label: string }[] = [{ model: 'jar', label: 'Glass jar' }, { model: 'stick-tube', label: 'Honey sticks' }, { model: 'portion-box', label: 'Portion packs' }];

/** Radio-style flavour picker (arrow keys move between flavours) with each format's concept render. */
export function FlavourExplorer({ flavours, locale, t }: { flavours: Flavour[]; locale: string; t: T }) {
  const [i, setI] = useState(0);
  const f = flavours[i];
  if (!f) return null;
  const move = (d: number) => setI((i + d + flavours.length) % flavours.length);
  return (
    <section className="flavour-explorer" style={{ ['--tone' as string]: f.accent }} aria-labelledby="fx-h">
      <h2 id="fx-h" className="visually-hidden"><Txt>{t.choose}</Txt></h2>
      <div role="radiogroup" aria-label={t.choose} className="chips flavour-picker"
        onKeyDown={(e) => { if (e.key === 'ArrowRight' || e.key === 'ArrowDown') { e.preventDefault(); move(1); } if (e.key === 'ArrowLeft' || e.key === 'ArrowUp') { e.preventDefault(); move(-1); } }}>
        {flavours.map((x, n) => (
          <button key={x.slug} type="button" role="radio" aria-checked={n === i} tabIndex={n === i ? 0 : -1} className="chip" data-selected={n === i || undefined}
            ref={(el) => { if (el && n === i && document.activeElement?.closest('.flavour-picker')) el.focus(); }} onClick={() => setI(n)}>
            <Icon name={flavourIcon(x)} className="chip-icon" />{x.name}
          </button>
        ))}
      </div>
      <div className="flavour-stage on-dark" aria-live="polite">
        <div className="flavour-copy">
          <p className="concept-flag"><Txt>{t.status}</Txt></p>
          <h3>{f.name} <Icon name={flavourIcon(f)} className="chip-icon" /></h3>
          <div className="actions">
            <Link className="button" href={`/${locale}/contact?topic=${encodeURIComponent(f.name)}`}>{t.ask.replace('{name}', f.name)}</Link>
            <Link className="button secondary" href={`/${locale}/collection?flavour=${f.slug}`}>{t.seeProducts.replace('{name}', f.name)}</Link>
          </div>
        </div>
        <ul className="flavour-formats" aria-label={t.formats}>
          {FORMATS.map((fm) => (
            <li key={fm.model}><img src={stillOf(fm.model, renderKey(f))} alt={`${f.name} honey, ${fm.label.toLowerCase()} (concept render)`} width={300} height={300} loading="lazy" decoding="async" /><span>{fm.label}</span></li>
          ))}
        </ul>
      </div>
    </section>
  );
}
