'use client';
/** Static-preview stand-ins for the buy box, wishlist button and cart (see lib/demo-cart). Clearly labelled as a demo. */
import Link from 'next/link';
import { useId, useState } from 'react';
import { inr } from '@/lib/shop';
import { demo, demoCount, demoSubtotal, DEMO_MAX_QTY, useDemo } from '@/lib/demo-cart';
import { EmptyState } from './EmptyState';

const DEMO_NOTE = 'Demo cart: saved only in this browser. Prices await confirmation and no order can be placed yet.';

/** Stock is not shown: a build-time snapshot cannot know live stock, so the demo allows up to DEMO_MAX_QTY. */
export function DemoAddToCart({ slug, name, price, locale }: { slug: string; name: string; price: string; stock: string; maxQty: number; locale: string }) {
  const s = useDemo(); const id = useId();
  const [qty, setQty] = useState(1); const [added, setAdded] = useState(false);
  const max = DEMO_MAX_QTY;
  const inCart = s.cart.find((l) => l.slug === slug)?.qty ?? 0;
  return (
    <div className="buy-box">
      <p className="buy-price"><span className="price">{inr(price)}</span> <span className="muted">+ tax, if applicable</span></p>
      <div className="actions">
        <label className="qty" htmlFor={`${id}-q`}><span>Quantity</span>
          <input id={`${id}-q`} type="number" inputMode="numeric" min={1} max={max} value={qty} onChange={(e) => setQty(Math.max(1, Math.min(max, Number(e.target.value) || 1)))} /></label>
        <button type="button" className="button" onClick={() => { demo.add({ slug, name, price }, qty); setAdded(true); }}>Add to cart</button>
        {(added || inCart > 0) && <Link className="button secondary" href={`/${locale}/cart`}>View cart{inCart ? ` (${inCart})` : ''}</Link>}
      </div>
      <p className="demo-note">{DEMO_NOTE}</p>
      <p role="status" className="visually-hidden">{added ? `${name} added to your cart` : ''}</p>
    </div>
  );
}

export function DemoWishlistButton({ slug, name, price }: { slug: string; name: string; price: string }) {
  const s = useDemo(); const saved = s.wishlist.some((w) => w.slug === slug);
  return <button type="button" className="link-button" aria-pressed={saved} onClick={() => demo.toggleSaved({ slug, name, price })}>
    {saved ? 'Saved to wishlist' : 'Save to wishlist'}</button>;
}

export function DemoCartView({ locale }: { locale: string }) {
  const s = useDemo(); const [emptied, setEmptied] = useState(false); const [msg, setMsg] = useState('');
  const setQty = (slug: string, q: number) => { if (q <= 0 && s.cart.length === 1) setEmptied(true); demo.setQty(slug, q); };
  const subtotal = demoSubtotal(s);
  return (
    <>
      <p className="demo-note">{DEMO_NOTE}</p>
      <p role="status" className="visually-hidden">{msg}</p>
      {!s.cart.length ? <EmptyState locale={locale} where="cart" title="Your cart is empty" text="Explore the collection to find a flavour and format for you." justEmptied={emptied}
        action={{ label: 'Browse the collection', href: `/${locale}/collection` }} /> : (
        <div className="shop-grid">
          <section aria-labelledby="cart-items"><h2 id="cart-items" className="visually-hidden">Items</h2>
            <ul className="cart-lines">{s.cart.map((l) => (
              <li key={l.slug} className="cart-line">
                <div><Link href={`/${locale}/collection/${l.slug}`}><b>{l.name}</b></Link></div>
                <div className="qty-edit">
                  <label className="visually-hidden" htmlFor={`q-${l.slug}`}>Quantity for {l.name}</label>
                  <input id={`q-${l.slug}`} type="number" inputMode="numeric" min={0} max={DEMO_MAX_QTY} value={l.qty} onChange={(e) => setQty(l.slug, Number(e.target.value))} />
                  <button type="button" className="link-button" onClick={() => { setQty(l.slug, 0); setMsg(`${l.name} removed`); }}>Remove<span className="visually-hidden"> {l.name}</span></button>
                </div>
                <div className="amount">{inr(Number(l.price) * l.qty)}<br /><span className="muted">{inr(l.price)} each</span></div>
              </li>))}
            </ul>
          </section>
          <aside className="summary" aria-labelledby="sum-h"><h2 id="sum-h">Order summary</h2>
            <dl className="totals">
              <dt>Items</dt><dd>{demoCount(s)}</dd>
              <dt className="grand">Subtotal</dt><dd className="grand">{inr(subtotal)}</dd>
            </dl>
            <p className="muted">Delivery and tax are added at checkout on the live shop.</p>
            <button type="button" className="button wide" disabled aria-describedby="co-note">Checkout</button>
            <p id="co-note" className="muted">Checkout opens with the live shop.</p>
            <button type="button" className="link-button" onClick={() => { setEmptied(true); demo.clear(); setMsg('Cart emptied'); }}>Empty cart</button>
          </aside>
        </div>
      )}
      <section className="demo-wishlist" aria-labelledby="wl-h" id="wishlist">
        <h2 id="wl-h">Your wishlist</h2>
        {!s.wishlist.length ? <p className="muted">Use “Save to wishlist” on any product to keep it here.</p> : (
          <ul className="order-list">{s.wishlist.map((w) => (
            <li key={w.slug}><Link href={`/${locale}/collection/${w.slug}`}><b>{w.name}</b></Link><span>{inr(w.price)}</span>
              <button type="button" className="link-button" onClick={() => { demo.add({ slug: w.slug, name: w.name, price: w.price }); setMsg(`${w.name} added to cart`); }}>Add to cart</button>
              <button type="button" className="link-button" onClick={() => demo.toggleSaved(w)}>Remove<span className="visually-hidden"> {w.name}</span></button>
            </li>))}
          </ul>
        )}
      </section>
    </>
  );
}
