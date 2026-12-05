'use client';
import Link from 'next/link';
import { useState } from 'react';
import { Txt } from '@/components/site/Txt';
import { SpinJar } from '@/components/motion/SpinJar';

/** Full-screen flavour section: the ground takes the flavour's colour, the name is set huge, thumbnails switch flavour.
 *  Flavour names, colours and approval come from the catalogue API; nothing here is a product claim. */
export type ShowcaseFlavour = { slug: string; name: string; accent: string; approved: boolean; jar: string; thumb: string; spin?: string[]; scene?: string };
type T = { title: string; body: string; choose: string; proposed: string; cta: string; seeProducts: string };

export function FlavourShowcase({ locale, flavours, t }: { locale: string; flavours: ShowcaseFlavour[]; t: T }) {
  const [i, setI] = useState(0);
  if (flavours.length === 0) return null;
  const f = flavours[Math.min(i, flavours.length - 1)];
  return (
    <section className="h-flavour" style={{ ['--c' as string]: f.accent }} aria-labelledby="h-flavour-title">
      <div className="wrap h-flavour-in">
        <p className="h-kicker"><Txt>{t.title}</Txt></p>
        <h2 id="h-flavour-title" className="h-flavour-name" aria-live="polite">{f.name}</h2>
        {!f.approved && <p className="h-flavour-tag">{t.proposed}</p>}
        {f.scene
          ? <img key={f.slug} className="h-flavour-jar h-flavour-scene" src={f.scene} alt="" width={1400} height={760} decoding="async" />
          : f.spin && f.spin.length > 1
          ? <SpinJar key={f.slug} className="h-flavour-jar" frames={f.spin} auto={false} turns={0} />
          : <img key={f.slug} className="h-flavour-jar" src={f.jar} alt="" width={900} height={900} loading="lazy" decoding="async" />}
        <div className="h-flavour-foot">
          <p className="h-flavour-body">{t.body}</p>
          <div className="h-actions">
            <Link className="button" href={`/${locale}/flavours`}><Txt>{t.cta}</Txt></Link>
            <Link className="button secondary" href={`/${locale}/collection?flavour=${f.slug}`}>{t.seeProducts.replace('{name}', f.name)}</Link>
          </div>
        </div>
        <div className="h-thumbs" role="group" aria-label={t.choose}>
          {flavours.map((x, k) => (
            <button key={x.slug} type="button" className="h-thumb" aria-pressed={k === i} aria-label={x.name} onClick={() => setI(k)}>
              <img src={x.thumb} alt="" width={72} height={72} loading="lazy" decoding="async" />
            </button>
          ))}
        </div>
      </div>
    </section>
  );
}
