'use client';
/** Customer-facing shop: add to cart, cart, checkout, simulated payment, order tracking. */
import Link from 'next/link';
import { useRouter, useSearchParams } from 'next/navigation';
import { useCallback, useEffect, useId, useState } from 'react';
import { errText, inr, isShopError, newKey, shop, type Address, type Cart, type OrderFull, type Payment } from '@/lib/shop';
import { useShop } from './ShopContext';
import { EmptyState } from './EmptyState';
import { STATIC_SITE } from '@/lib/site-mode';
import { DemoAddToCart, DemoCartView } from './DemoCart';

const EMPTY_TEXT = 'Explore the collection to find a flavour and format for you.';

const Alert = ({ msg }: { msg: string }) => (msg ? <p className="notice error" role="alert">{msg}</p> : null);

// ------------------------------------------------------------------ add to cart (product page)
function AddToCartLive({ slug, name, price, stock, maxQty, locale }: { slug: string; name: string; price: string; stock: string; maxQty: number; locale: string }) {
  const { enabled, setCart } = useShop();
  const [qty, setQty] = useState(1); const [state, setState] = useState<'idle' | 'busy' | 'added'>('idle'); const [err, setErr] = useState('');
  const id = useId();
  if (!enabled) return null;
  const out = stock === 'out_of_stock' || maxQty < 1;
  return (
    <div className="buy-box">
      <p className="buy-price"><span className="price">{inr(price)}</span> <span className="muted">+ tax, if applicable, at checkout</span></p>
      <p className={`stock ${stock}`}>{out ? 'Out of stock' : stock === 'low_stock' ? 'Low stock: order soon' : 'In stock'}</p>
      {!out && <div className="actions">
        <label className="qty" htmlFor={`${id}-q`}><span>Quantity</span>
          <input id={`${id}-q`} type="number" inputMode="numeric" min={1} max={maxQty} value={qty} onChange={(e) => setQty(Math.max(1, Math.min(maxQty, Number(e.target.value) || 1)))} /></label>
        <button type="button" className="button" disabled={state === 'busy'} onClick={async () => {
          setState('busy'); setErr('');
          try { setCart(await shop<Cart>('POST', '/cart/items', { slug, quantity: qty })); setState('added'); }
          catch (e) { setErr(errText(e)); setState('idle'); }
        }}>{state === 'busy' ? 'Adding…' : 'Add to cart'}</button>
        {state === 'added' && <Link className="button secondary" href={`/${locale}/cart`}>View cart</Link>}
      </div>}
      <p role="status" className="visually-hidden">{state === 'added' ? `${name} added to your cart` : ''}</p>
      <Alert msg={err} />
    </div>
  );
}

// ------------------------------------------------------------------ cart
function CartViewLive({ locale }: { locale: string }) {
  const { setCart: setCount, ready, enabled } = useShop();
  const [cart, setCart] = useState<Cart | null>(null); const [err, setErr] = useState(''); const [ship, setShip] = useState('standard');
  const [emptied, setEmptied] = useState(false); // the user just removed the last item
  const load = useCallback(() => shop<Cart>('GET', `/cart?shipping=${ship}`).then((c) => { setCart(c); setCount(c); }).catch((e) => setErr(errText(e))), [ship, setCount]);
   
  useEffect(() => { load(); }, [load]);
  const apply = async (fn: () => Promise<Cart>) => { setErr(''); try { const c = await fn(); if (cart?.items.length && !c.items.length) setEmptied(true); setCart(c); setCount(c); } catch (e) { setErr(errText(e)); } };
  if (ready && !enabled) return <p className="notice">Online ordering is not open yet. You can still <Link href={`/${locale}/enquiry`}>send an enquiry</Link>.</p>;
  if (!cart) return <p>Loading your cart…</p>;
  if (!cart.items.length) return <EmptyState locale={locale} where="cart" title="Your cart is empty" text={EMPTY_TEXT} justEmptied={emptied}
    action={{ label: 'Browse the collection', href: `/${locale}/collection` }} flavours wishlist />;
  return (
    <div className="shop-grid">
      <section aria-labelledby="cart-items"><h2 id="cart-items" className="visually-hidden">Items</h2>
        <ul className="cart-lines">{cart.items.map((l) => (
          <li key={l.id} className="cart-line">
            <div><Link href={`/${locale}/collection/${l.slug}`}><b>{l.name}</b></Link><br /><span className="muted">{[l.size, l.pack].filter(Boolean).join(' · ')}</span>
              {l.problems.map((p) => <p key={p} className="problem">{p}</p>)}</div>
            <div className="qty-edit">
              <label className="visually-hidden" htmlFor={`q-${l.id}`}>Quantity for {l.name}</label>
              <input id={`q-${l.id}`} type="number" min={0} max={200} defaultValue={l.quantity} onBlur={(e) => { const q = Number(e.target.value); if (q !== l.quantity) apply(() => shop<Cart>('PATCH', `/cart/items/${l.id}`, { quantity: q })); }} />
              <button type="button" className="link-button" onClick={() => apply(() => shop<Cart>('PATCH', `/cart/items/${l.id}`, { quantity: 0 }))}>Remove<span className="visually-hidden"> {l.name}</span></button>
            </div>
            <div className="amount">{inr(l.line_total)}<br /><span className="muted">{inr(l.price)} each</span></div>
          </li>))}
        </ul>
        <form className="coupon" onSubmit={(e) => { e.preventDefault(); const code = String(new FormData(e.currentTarget).get('code') ?? ''); apply(() => shop<Cart>('POST', '/cart/coupon', { code })); }}>
          <div className="field"><label htmlFor="cc">Coupon code</label><input id="cc" name="code" defaultValue={cart.coupon ?? ''} autoComplete="off" /></div>
          <button className="button secondary">Apply</button>
          {cart.coupon && <button type="button" className="link-button" onClick={() => apply(() => shop<Cart>('POST', '/cart/coupon', { code: '' }))}>Remove coupon</button>}
        </form>
        {cart.coupon_error && <p className="notice error" role="alert">{cart.coupon_error}</p>}
      </section>
      <Summary cart={cart} ship={ship} setShip={setShip}>
        <Alert msg={err} />
        <Link className={`button wide ${cart.ok ? '' : 'disabled'}`} aria-disabled={!cart.ok} href={cart.ok ? `/${locale}/checkout?shipping=${ship}` : '#'}>Checkout</Link>
        {!cart.ok && <p className="muted">Fix the highlighted items to continue.</p>}
      </Summary>
    </div>
  );
}

function Summary({ cart, ship, setShip, children }: { cart: Cart; ship: string; setShip: (s: string) => void; children?: React.ReactNode }) {
  return (
    <aside className="summary" aria-labelledby="sum-h"><h2 id="sum-h">Order summary</h2>
      <fieldset className="ship-methods"><legend>Delivery</legend>{cart.shipping_methods.map((m) => (
        <label key={m.code}><input type="radio" name="ship" value={m.code} checked={ship === m.code} onChange={() => setShip(m.code)} />
          {m.label} — {m.free_over && Number(cart.subtotal) >= m.free_over ? 'free' : inr(m.price)}{m.free_over ? <small className="muted"> (free over {inr(m.free_over)})</small> : null}</label>))}
      </fieldset>
      <dl className="totals">
        <dt>Subtotal</dt><dd>{inr(cart.subtotal)}</dd>
        {Number(cart.discount) > 0 && <><dt>Discount{cart.coupon ? ` (${cart.coupon})` : ''}</dt><dd>−{inr(cart.discount)}</dd></>}
        <dt>Delivery</dt><dd>{Number(cart.shipping) ? inr(cart.shipping) : 'Free'}</dd>
        <dt>{cart.tax_label}</dt><dd>{inr(cart.tax)}</dd>
        <dt className="grand">Total</dt><dd className="grand">{inr(cart.total)}</dd>
      </dl>
      {children}
    </aside>
  );
}

// ------------------------------------------------------------------ checkout
const FIELDS: [keyof Address, string, string, boolean][] = [['name', 'Full name', 'name', true], ['phone', 'Mobile number', 'tel', true], ['line1', 'Address line 1', 'address-line1', true],
  ['line2', 'Address line 2 (optional)', 'address-line2', false], ['city', 'City', 'address-level2', true], ['state', 'State', 'address-level1', true], ['postal_code', 'PIN code', 'postal-code', true]];

export function CheckoutView({ locale }: { locale: string }) {
  const router = useRouter(); const params = useSearchParams();
  const { me, ready, setCart: setCount } = useShop();
  const [ship, setShip] = useState(params.get('shipping') ?? 'standard');
  const [cart, setCart] = useState<Cart | null>(null); const [addresses, setAddresses] = useState<Address[]>([]); const [pick, setPick] = useState<string>('new');
  const [err, setErr] = useState(''); const [busy, setBusy] = useState(false); const [key] = useState(newKey);
  useEffect(() => { shop<Cart>('GET', `/cart?shipping=${ship}`).then(setCart).catch((e) => setErr(errText(e))); }, [ship]);
  useEffect(() => {
    if (!me) return;
    shop<{ items: Address[] }>('GET', '/addresses').then((r) => { setAddresses(r.items); const d = r.items.find((a) => a.is_default) ?? r.items[0]; if (d) setPick(d.id); }).catch(() => {});
  }, [me]);
  if (!cart || !ready) return <p>Loading checkout…</p>;
  if (!cart.items.length) return <EmptyState locale={locale} where="checkout" title="Your cart is empty" text={EMPTY_TEXT}
    action={{ label: 'Browse the collection', href: `/${locale}/collection` }} flavours wishlist />;
  const submit = async (fd: FormData) => {
    setBusy(true); setErr('');
    const address = pick === 'new' ? Object.fromEntries(FIELDS.map(([k]) => [k, String(fd.get(k) ?? '').trim() || null])) : undefined;
    try {
      const r = await shop<{ number: string; access?: string; payment: Payment | null }>('POST', '/checkout', {
        email: me ? undefined : fd.get('email'), address_id: pick !== 'new' ? pick : undefined, address, save_address: fd.get('save') === 'on',
        shipping_method: ship, notes: fd.get('notes') || null, accept_terms: fd.get('terms') === 'on', expected_total: cart.total,
      }, { 'Idempotency-Key': key });
      setCount({ ...cart, count: 0 });
      if (r.access) sessionStorage.setItem(`honeish-order-${r.number}`, r.access);
      if (r.payment?.redirect) router.push(r.payment.redirect.replace(/^\/en\//, `/${locale}/`));
      else router.push(`/${locale}/account/orders/${r.number}`);
    } catch (e) {
      if (isShopError(e) && e.code === 'price_changed') { setCart(await shop<Cart>('GET', `/cart?shipping=${ship}`)); }
      setErr(errText(e)); setBusy(false);
    }
  };
  return (
    <form className="shop-grid" onSubmit={(e) => { e.preventDefault(); submit(new FormData(e.currentTarget)); }} noValidate={false}>
      <div className="form">
        <fieldset className="field"><legend>Contact</legend>
          {me ? <p>Signed in as <b>{me.email}</b></p> : <>
            <div className="field"><label htmlFor="em">Email</label><input id="em" name="email" type="email" autoComplete="email" required /><span className="hint">For your order confirmation and tracking link.</span></div>
            <p className="muted">Have an account? <Link href={`/${locale}/account/login?next=/${locale}/checkout`}>Sign in</Link> to use saved addresses and see your orders.</p></>}
        </fieldset>
        <fieldset className="field"><legend>Delivery address (India only)</legend>
          {addresses.length > 0 && <div className="addr-pick">{addresses.map((a) => (
            <label key={a.id}><input type="radio" name="addr" checked={pick === a.id} onChange={() => setPick(a.id)} /> {a.label ? <b>{a.label}: </b> : null}{a.name}, {a.line1}, {a.city} {a.postal_code}</label>))}
            <label><input type="radio" name="addr" checked={pick === 'new'} onChange={() => setPick('new')} /> A new address</label></div>}
          {pick === 'new' && <div className="form-row">{FIELDS.map(([k, label, ac, req]) => (
            <div className="field" key={k}><label htmlFor={`a-${k}`}>{label}</label><input id={`a-${k}`} name={k} autoComplete={`shipping ${ac}`} required={req}
              {...(k === 'postal_code' ? { inputMode: 'numeric', pattern: '[0-9]{6}', title: 'Six-digit PIN code' } : {})} {...(k === 'phone' ? { type: 'tel' } : {})} /></div>))}
            {me && <label className="check"><input type="checkbox" name="save" defaultChecked /> Save this address to my account</label>}</div>}
        </fieldset>
        <div className="field"><label htmlFor="notes">Delivery note (optional)</label><textarea id="notes" name="notes" maxLength={500} rows={3} /></div>
        <label className="check"><input type="checkbox" name="terms" required /> I accept the <Link href={`/${locale}/legal/terms`} target="_blank">terms of sale</Link> and <Link href={`/${locale}/legal/privacy`} target="_blank">privacy policy</Link>.</label>
      </div>
      <Summary cart={cart} ship={ship} setShip={setShip}>
        <ul className="mini-lines">{cart.items.map((l) => <li key={l.id}>{l.quantity} × {l.name}<span>{inr(l.line_total)}</span></li>)}</ul>
        <Alert msg={err} />
        <button className="button wide" disabled={busy || !cart.ok}>{busy ? 'Placing order…' : `Place order · ${inr(cart.total)}`}</button>
        <p className="muted small">You will be taken to the payment page. In this demo environment payments are simulated and no money moves.</p>
      </Summary>
    </form>
  );
}

// ------------------------------------------------------------------ simulated payment page
export function PaySimulator({ refId, locale }: { refId: string; locale: string }) {
  const router = useRouter();
  const [info, setInfo] = useState<{ amount: string; status: string; order: string; order_status: string } | null>(null); const [err, setErr] = useState(''); const [busy, setBusy] = useState(false);
  useEffect(() => { shop<typeof info>('GET', `/pay/simulated/${refId}`).then(setInfo).catch((e) => setErr(errText(e))); }, [refId]);
  const go = async (outcome: 'captured' | 'failed' | 'pending') => {
    setBusy(true); setErr('');
    try {
      const r = await shop<{ order: string }>('POST', `/pay/simulated/${refId}`, { outcome });
      // the guest access token stays in sessionStorage (set at checkout), never in the URL
      router.push(`/${locale}/account/orders/${r.order}?paid=${outcome}`);
    } catch (e) { setErr(errText(e)); setBusy(false); }
  };
  return (
    <div className="sim">
      <p className="sim-badge">Simulated payment · sandbox</p>
      <h1>Pay {info ? inr(info.amount) : '…'}</h1>
      {info && <p className="muted">Order {info.order}</p>}
      <p className="notice">This is the development payment simulator. No card details are collected and no money moves. Choose an outcome to test the order flow.</p>
      <Alert msg={err} />
      {info && info.status !== 'captured' && info.order_status === 'pending_payment' ? (
        <div className="sim-actions">
          <button className="button" disabled={busy} onClick={() => go('captured')}>Payment succeeds</button>
          <button className="button secondary" disabled={busy} onClick={() => go('failed')}>Payment fails</button>
          <button className="button secondary" disabled={busy} onClick={() => go('pending')}>Bank keeps it pending</button>
        </div>
      ) : info ? <p>This payment is already {info.status}. <Link href={`/${locale}/account/orders/${info.order}`}>View the order</Link></p> : null}
    </div>
  );
}

// ------------------------------------------------------------------ order detail / tracking
const STEPS = ['pending_payment', 'paid', 'processing', 'packed', 'shipped', 'delivered'];
const STEP_LABEL: Record<string, string> = { pending_payment: 'Payment', paid: 'Confirmed', processing: 'Preparing', packed: 'Packed', shipped: 'Shipped', delivered: 'Delivered' };

export function OrderView({ number, locale }: { number: string; locale: string }) {
  const params = useSearchParams(); const { me } = useShop();
  const access = params.get('access') ?? (typeof window !== 'undefined' ? sessionStorage.getItem(`honeish-order-${number}`) : null);
  const q = access ? `?access=${encodeURIComponent(access)}` : '';
  const [o, setO] = useState<OrderFull | null>(null); const [err, setErr] = useState(''); const [busy, setBusy] = useState(false); const [returning, setReturning] = useState(false);
  const load = useCallback(() => shop<OrderFull>('GET', `/orders/${number}${q}`).then(setO).catch((e) => setErr(errText(e, 'We could not find this order.'))), [number, q]);
   
  useEffect(() => { load(); }, [load]);
  if (!o) return err ? <><Alert msg={err} /><p><Link href={`/${locale}/account/login`}>Sign in</Link> to see your orders.</p></> : <p>Loading order…</p>;
  const paidFlag = params.get('paid');
  const idx = STEPS.indexOf(o.status);
  const act = async (fn: () => Promise<unknown>) => { setBusy(true); setErr(''); try { await fn(); await load(); } catch (e) { setErr(errText(e)); } finally { setBusy(false); } };
  return (
    <div className="order-view">
      {paidFlag === 'captured' && o.payment_status === 'paid' && <p className="notice success" role="status">Thank you — your payment was received and your order is confirmed. A confirmation is in your messages.</p>}
      {paidFlag === 'failed' && <p className="notice error" role="alert">The payment did not go through. Your order is saved: you can try again below.</p>}
      {paidFlag === 'pending' && <p className="notice" role="status">Your bank has not confirmed the payment yet. We will update this page as soon as it does.</p>}
      <Alert msg={err} />
      <p className="order-meta">Placed {new Date(o.placed_at).toLocaleString('en-IN', { dateStyle: 'medium', timeStyle: 'short' })} · <b>{o.status_label}</b></p>
      {!['cancelled', 'returned'].includes(o.status) ? (
        <ol className="progress" aria-label="Order progress">{STEPS.map((s, i) => <li key={s} data-done={i <= idx || undefined} aria-current={i === idx ? 'step' : undefined}>{STEP_LABEL[s]}</li>)}</ol>
      ) : <p className="notice">This order was {o.status}.{Number(o.refunded) > 0 ? ` ${inr(o.refunded)} has been refunded to the original payment method.` : ''}</p>}
      <div className="shop-grid">
        <section>
          <h2>Items</h2>
          <ul className="mini-lines">{o.items.map((i, k) => <li key={k}>{i.quantity} × {i.name}<span>{inr(i.line_total)}</span></li>)}</ul>
          {o.shipments.length > 0 && <><h2>Shipment</h2>{o.shipments.map((s, k) => <p key={k}>{s.carrier}{s.tracking ? ` · tracking ${s.tracking}` : ''} · {s.status}</p>)}</>}
          <h2>Delivery address</h2>
          <address>{[o.address.name, o.address.line1, o.address.line2, `${o.address.city ?? ''} ${o.address.postal_code ?? ''}`, o.address.state].filter(Boolean).join(', ')}</address>
          <h2>Updates</h2>
          <ol className="timeline">{o.timeline.map((t, k) => <li key={k}><time>{new Date(t.at).toLocaleString('en-IN', { dateStyle: 'medium', timeStyle: 'short' })}</time> {t.message}</li>)}</ol>
        </section>
        <aside className="summary"><h2>Payment</h2>
          <dl className="totals"><dt>Subtotal</dt><dd>{inr(o.subtotal)}</dd>{Number(o.discount) > 0 && <><dt>Discount</dt><dd>−{inr(o.discount)}</dd></>}
            <dt>Delivery</dt><dd>{Number(o.shipping) ? inr(o.shipping) : 'Free'}</dd><dt>{o.tax_label}</dt><dd>{inr(o.tax)}</dd>
            <dt className="grand">Total</dt><dd className="grand">{inr(o.total)}</dd>{Number(o.refunded) > 0 && <><dt>Refunded</dt><dd>−{inr(o.refunded)}</dd></>}</dl>
          <div className="stack">
            {o.status === 'pending_payment' && <button className="button wide" disabled={busy} onClick={() => act(async () => {
              const r = await shop<{ payment: Payment }>('POST', `/orders/${number}/retry-payment${q}`);
              if (r.payment.redirect) window.location.assign(r.payment.redirect.replace(/^\/en\//, `/${locale}/`));
            })}>Pay now</button>}
            {o.invoice_available && <a className="button secondary wide" href={`/api/v1/shop/orders/${number}/invoice${q}`}>Download invoice (PDF)</a>}
            {o.can_cancel && <button className="button secondary wide" disabled={busy} onClick={() => { if (confirm(o.payment_status === 'paid' ? 'Cancel this order? The full amount will be refunded.' : 'Cancel this order?')) act(() => shop('POST', `/orders/${number}/cancel${q}`)); }}>Cancel order</button>}
            {o.can_return && me && !returning && <button className="button secondary wide" onClick={() => setReturning(true)}>Request a return</button>}
          </div>
          {returning && <form className="form" onSubmit={(e) => { e.preventDefault(); const fd = new FormData(e.currentTarget);
            act(async () => { await shop('POST', `/orders/${number}/return`, { reason: fd.get('reason'), resolution: fd.get('resolution') }); setReturning(false); }); }}>
            <div className="field"><label htmlFor="rr">What went wrong?</label><textarea id="rr" name="reason" minLength={10} maxLength={2000} required rows={4} /></div>
            <div className="field"><label htmlFor="rres">I would like</label><select id="rres" name="resolution"><option value="refund">A refund</option><option value="replacement">A replacement</option></select></div>
            <button className="button" disabled={busy}>Send return request</button></form>}
          <p className="muted small">Questions? <Link href={`/${locale}/support`}>Contact support</Link> with your order number {o.number}.</p>
        </aside>
      </div>
    </div>
  );
}

/** Static GitHub Pages preview: no server to send to (see lib/site-mode). */
export function AddToCart(props: Parameters<typeof AddToCartLive>[0]) {
  return STATIC_SITE ? <DemoAddToCart {...props} /> : <AddToCartLive {...props} />;
}
/** Static preview: the browser-only demo cart (lib/demo-cart). */
export function CartView(props: { locale: string }) {
  return STATIC_SITE ? <DemoCartView {...props} /> : <CartViewLive {...props} />;
}
