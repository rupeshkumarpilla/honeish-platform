'use client';
/** Customer accounts: register, verify, sign in, password reset, and the account area (orders, profile, addresses, wishlist). */
import Link from 'next/link';
import { useRouter, useSearchParams } from 'next/navigation';
import { useCallback, useEffect, useState } from 'react';
import { errText, inr, isShopError, shop, type Address, type CartLine, type Me, type OrderSummary } from '@/lib/shop';
import { useShop } from './ShopContext';
import { EmptyState } from './EmptyState';
import { DemoWishlistButton } from './DemoCart';
import { STATIC_SITE } from '@/lib/site-mode';

const Alert = ({ msg, ok }: { msg: string; ok?: boolean }) => (msg ? <p className={`notice ${ok ? 'success' : 'error'}`} role={ok ? 'status' : 'alert'}>{msg}</p> : null);
const safeNext = (n: string | null, locale: string) => (n && /^\/[a-z]{2}\/[\w\-/?=&]*$/.test(n) && !n.startsWith('//') ? n : `/${locale}/account`);

export function LoginForm({ locale }: { locale: string }) {
  const router = useRouter(); const params = useSearchParams(); const { setMe, refresh } = useShop();
  const [err, setErr] = useState(''); const [busy, setBusy] = useState(false);
  return (
    <form className="form narrow" onSubmit={async (e) => {
      e.preventDefault(); const fd = new FormData(e.currentTarget); setBusy(true); setErr('');
      try { setMe(await shop<Me>('POST', '/auth/login', { email: fd.get('email'), password: fd.get('password') })); await refresh(); router.push(safeNext(params.get('next'), locale)); }
      catch (x) { setErr(isShopError(x) && x.status === 429 ? 'Too many attempts. Please wait a few minutes.' : errText(x)); setBusy(false); }
    }}>
      {params.get('verified') && <Alert ok msg="Your email is confirmed. Sign in to continue." />}
      {params.get('reset') && <Alert ok msg="Your password has been changed. Sign in with the new password." />}
      <div className="field"><label htmlFor="em">Email</label><input id="em" name="email" type="email" autoComplete="email" required /></div>
      <div className="field"><label htmlFor="pw">Password</label><input id="pw" name="password" type="password" autoComplete="current-password" required /></div>
      <Alert msg={err} />
      <button className="button" disabled={busy}>{busy ? 'Signing in…' : 'Sign in'}</button>
      <p><Link href={`/${locale}/account/forgot`}>Forgot your password?</Link> · <Link href={`/${locale}/account/register`}>Create an account</Link></p>
    </form>
  );
}

export function RegisterForm({ locale }: { locale: string }) {
  const [done, setDone] = useState(false); const [err, setErr] = useState(''); const [busy, setBusy] = useState(false);
  if (done) return <div className="notice success" role="status"><p><b>Check your email.</b> We sent a link to confirm your address. It expires in 48 hours.</p></div>;
  return (
    <form className="form narrow" onSubmit={async (e) => {
      e.preventDefault(); const fd = new FormData(e.currentTarget); setBusy(true); setErr('');
      if (fd.get('password') !== fd.get('password2')) { setErr('The two passwords do not match.'); setBusy(false); return; }
      try { await shop('POST', '/auth/register', { name: fd.get('name'), email: fd.get('email'), phone: fd.get('phone') || null, password: fd.get('password'),
        marketing_consent: fd.get('marketing') === 'on', accept_terms: fd.get('terms') === 'on' }); setDone(true); }
      catch (x) { setErr(errText(x)); setBusy(false); }
    }}>
      <div className="field"><label htmlFor="rn">Full name</label><input id="rn" name="name" autoComplete="name" required minLength={2} /></div>
      <div className="field"><label htmlFor="re">Email</label><input id="re" name="email" type="email" autoComplete="email" required /></div>
      <div className="field"><label htmlFor="rp">Mobile (optional)</label><input id="rp" name="phone" type="tel" autoComplete="tel" /></div>
      <div className="field"><label htmlFor="rpw">Password</label><input id="rpw" name="password" type="password" autoComplete="new-password" required minLength={10} aria-describedby="rpw-h" />
        <span className="hint" id="rpw-h">At least 10 characters. A short phrase is easiest to remember.</span></div>
      <div className="field"><label htmlFor="rpw2">Repeat password</label><input id="rpw2" name="password2" type="password" autoComplete="new-password" required minLength={10} /></div>
      <label className="check"><input type="checkbox" name="marketing" /> Send me occasional news and offers (optional)</label>
      <label className="check"><input type="checkbox" name="terms" required /> I accept the <Link href={`/${locale}/legal/terms`} target="_blank">terms</Link> and <Link href={`/${locale}/legal/privacy`} target="_blank">privacy policy</Link>.</label>
      <Alert msg={err} />
      <button className="button" disabled={busy}>{busy ? 'Creating account…' : 'Create account'}</button>
      <p>Already have an account? <Link href={`/${locale}/account/login`}>Sign in</Link></p>
    </form>
  );
}

export function VerifyEmail({ locale }: { locale: string }) {
  const params = useSearchParams(); const router = useRouter(); const [err, setErr] = useState(''); const [busy, setBusy] = useState(false);
  const token = params.get('token') ?? '';
  // Verification is an explicit button press so link scanners that prefetch URLs cannot consume the token.
  return (<div className="form narrow">
    {token ? <button className="button" disabled={busy} onClick={async () => { setBusy(true); try { await shop('POST', '/auth/verify', { token }); router.push(`/${locale}/account/login?verified=1`); } catch (x) { setErr(errText(x)); setBusy(false); } }}>Confirm my email address</button>
      : <p>This link is incomplete. Open the link from your email again.</p>}
    <Alert msg={err} /></div>);
}

export function ForgotForm({ locale }: { locale: string }) {
  const [done, setDone] = useState(false); const [err, setErr] = useState('');
  if (done) return <p className="notice success" role="status">If an account exists for that email, we have sent a link to reset the password. It expires in 1 hour.</p>;
  return (<form className="form narrow" onSubmit={async (e) => { e.preventDefault(); try { await shop('POST', '/auth/forgot', { email: new FormData(e.currentTarget).get('email') }); setDone(true); } catch (x) { setErr(errText(x)); } }}>
    <div className="field"><label htmlFor="fe">Email</label><input id="fe" name="email" type="email" autoComplete="email" required /></div>
    <Alert msg={err} /><button className="button">Send reset link</button><p><Link href={`/${locale}/account/login`}>Back to sign in</Link></p></form>);
}

export function ResetForm({ locale }: { locale: string }) {
  const params = useSearchParams(); const router = useRouter(); const [err, setErr] = useState('');
  return (<form className="form narrow" onSubmit={async (e) => {
    e.preventDefault(); const fd = new FormData(e.currentTarget);
    if (fd.get('password') !== fd.get('password2')) { setErr('The two passwords do not match.'); return; }
    try { await shop('POST', '/auth/reset', { token: params.get('token'), password: fd.get('password') }); router.push(`/${locale}/account/login?reset=1`); } catch (x) { setErr(errText(x)); }
  }}>
    <div className="field"><label htmlFor="np">New password</label><input id="np" name="password" type="password" autoComplete="new-password" minLength={10} required /></div>
    <div className="field"><label htmlFor="np2">Repeat new password</label><input id="np2" name="password2" type="password" autoComplete="new-password" minLength={10} required /></div>
    <Alert msg={err} /><button className="button">Change password</button></form>);
}

// ------------------------------------------------------------------ account area
const TABS = [['orders', 'Orders'], ['profile', 'Profile'], ['addresses', 'Addresses'], ['wishlist', 'Wishlist']] as const;

export function AccountHome({ locale }: { locale: string }) {
  const { me, ready, setMe, refresh } = useShop(); const router = useRouter(); const params = useSearchParams();
  const tab = params.get('tab') ?? 'orders';
  useEffect(() => { if (ready && !me) router.replace(`/${locale}/account/login?next=/${locale}/account`); }, [ready, me, router, locale]);
  if (!me) return <p>Loading…</p>;
  return (<div>
    <div className="account-head"><p>Signed in as <b>{me.name}</b> · {me.email}{me.kind === 'wholesale' ? ' · wholesale account' : ''}</p>
      <button className="link-button" onClick={async () => { await shop('POST', '/auth/logout'); setMe(null); await refresh(); router.push(`/${locale}`); }}>Sign out</button></div>
    <nav className="chips" aria-label="Account sections">{TABS.map(([k, l]) => <Link key={k} className="chip" aria-current={tab === k ? 'true' : undefined} href={`/${locale}/account?tab=${k}`}>{l}</Link>)}</nav>
    <div className="account-body">{tab === 'profile' ? <Profile me={me} locale={locale} /> : tab === 'addresses' ? <Addresses /> : tab === 'wishlist' ? <Wishlist locale={locale} /> : <Orders locale={locale} />}</div>
  </div>);
}

function Orders({ locale }: { locale: string }) {
  const [rows, setRows] = useState<OrderSummary[] | null>(null);
  useEffect(() => { shop<{ items: OrderSummary[] }>('GET', '/orders').then((r) => setRows(r.items)).catch(() => setRows([])); }, []);
  if (!rows) return <p>Loading orders…</p>;
  if (!rows.length) return <EmptyState locale={locale} where="orders" level={3} icon="document" title="No orders yet" text="Your orders and their tracking will appear here."
    action={{ label: 'Browse the collection', href: `/${locale}/collection` }} />;
  return <ul className="order-list">{rows.map((o) => <li key={o.number}><Link href={`/${locale}/account/orders/${o.number}`}><b>{o.number}</b></Link>
    <span>{new Date(o.placed_at).toLocaleDateString('en-IN', { dateStyle: 'medium' })}</span><span>{o.items.reduce((n, i) => n + i.quantity, 0)} item(s)</span>
    <span>{inr(o.total)}</span><span className={`state ${o.status}`}>{o.status_label}</span></li>)}</ul>;
}

function Profile({ me, locale }: { me: Me; locale: string }) {
  const { setMe, refresh } = useShop(); const router = useRouter(); const [msg, setMsg] = useState(''); const [err, setErr] = useState('');
  return (<div className="form narrow">
    <form className="form" onSubmit={async (e) => { e.preventDefault(); const fd = new FormData(e.currentTarget); setMsg(''); setErr('');
      try { setMe(await shop<Me>('PATCH', '/me', { name: fd.get('name'), phone: fd.get('phone') || null, marketing_consent: fd.get('marketing') === 'on' })); setMsg('Saved.'); } catch (x) { setErr(errText(x)); } }}>
      <div className="field"><label htmlFor="pn">Full name</label><input id="pn" name="name" defaultValue={me.name} required minLength={2} autoComplete="name" /></div>
      <div className="field"><label htmlFor="pp">Mobile</label><input id="pp" name="phone" type="tel" defaultValue={me.phone ?? ''} autoComplete="tel" /></div>
      <div className="field"><span>Email</span><span className="muted">{me.email} (contact support to change it)</span></div>
      <label className="check"><input type="checkbox" name="marketing" defaultChecked={me.marketing_consent} /> Send me occasional news and offers</label>
      <Alert msg={msg} ok /><Alert msg={err} /><button className="button">Save profile</button>
    </form>
    <p><Link href={`/${locale}/account/forgot`}>Change password</Link></p>
    <details className="danger-zone"><summary>Delete my account</summary>
      <p>Your profile, addresses and wishlist are removed. Orders are kept, without your name and contact details, because tax law requires invoices to be retained.</p>
      <button className="button secondary" onClick={async () => { if (!confirm('Delete your account permanently? This cannot be undone.')) return;
        try { await shop('POST', '/me/delete', { confirm: true }); setMe(null); await refresh(); router.push(`/${locale}`); } catch (x) { setErr(errText(x)); } }}>Delete account</button></details>
  </div>);
}

const AF: [keyof Address, string, string, boolean][] = [['label', 'Label (e.g. Home)', 'off', false], ['name', 'Full name', 'name', true], ['phone', 'Mobile', 'tel', true],
  ['line1', 'Address line 1', 'address-line1', true], ['line2', 'Address line 2', 'address-line2', false], ['city', 'City', 'address-level2', true], ['state', 'State', 'address-level1', true], ['postal_code', 'PIN code', 'postal-code', true]];

function Addresses() {
  const [rows, setRows] = useState<Address[] | null>(null); const [edit, setEdit] = useState<Address | 'new' | null>(null); const [err, setErr] = useState('');
  const load = useCallback(() => shop<{ items: Address[] }>('GET', '/addresses').then((r) => setRows(r.items)), []);
   
  useEffect(() => { load(); }, [load]);
  if (!rows) return <p>Loading…</p>;
  const cur = edit && edit !== 'new' ? edit : null;
  return (<div>
    <ul className="addr-list">{rows.map((a) => <li key={a.id}><address>{a.label && <b>{a.label}{a.is_default ? ' (default)' : ''}<br /></b>}{a.name}, {a.line1}{a.line2 ? `, ${a.line2}` : ''}, {a.city} {a.postal_code}, {a.state}</address>
      <button className="link-button" onClick={() => setEdit(a)}>Edit</button><button className="link-button" onClick={async () => { if (confirm('Remove this address?')) { await shop('DELETE', `/addresses/${a.id}`); load(); } }}>Remove</button></li>)}</ul>
    {!edit && <button className="button secondary" onClick={() => setEdit('new')}>Add an address</button>}
    {edit && <form className="form" onSubmit={async (e) => { e.preventDefault(); const fd = new FormData(e.currentTarget); setErr('');
      const body = { ...Object.fromEntries(AF.map(([k]) => [k, String(fd.get(k) ?? '').trim() || null])), is_default: fd.get('is_default') === 'on' };
      try { await shop(cur ? 'PUT' : 'POST', cur ? `/addresses/${cur.id}` : '/addresses', body); setEdit(null); load(); } catch (x) { setErr(errText(x)); } }}>
      <div className="form-row">{AF.map(([k, l, ac, req]) => <div className="field" key={k}><label htmlFor={`ad-${k}`}>{l}</label>
        <input id={`ad-${k}`} name={k} defaultValue={cur ? String(cur[k] ?? '') : ''} required={req} autoComplete={ac} /></div>)}</div>
      <label className="check"><input type="checkbox" name="is_default" defaultChecked={cur?.is_default} /> Use as my default address</label>
      <Alert msg={err} /><div className="actions"><button className="button">Save address</button><button type="button" className="button secondary" onClick={() => setEdit(null)}>Cancel</button></div></form>}
  </div>);
}

function Wishlist({ locale }: { locale: string }) {
  const { setCart } = useShop(); const [rows, setRows] = useState<CartLine[] | null>(null); const [msg, setMsg] = useState('');
  const load = useCallback(() => shop<{ items: CartLine[] }>('GET', '/wishlist').then((r) => setRows(r.items)), []);
   
  useEffect(() => { load(); }, [load]);
  if (!rows) return <p>Loading…</p>;
  if (!rows.length) return <EmptyState locale={locale} where="wishlist" level={3} icon="heart" title="Your wishlist is empty" text="Use “Save to wishlist” on any product to keep it here."
    action={{ label: 'Browse the collection', href: `/${locale}/collection` }} flavours />;
  return (<><p role="status" className="visually-hidden">{msg}</p><ul className="order-list">{rows.map((p) => <li key={p.slug}><Link href={`/${locale}/collection/${p.slug}`}><b>{p.name}</b></Link><span>{inr(p.price)}</span>
    <button className="link-button" disabled={!p.price || p.available < 1} onClick={async () => { setCart(await shop('POST', '/cart/items', { slug: p.slug, quantity: 1 })); setMsg(`${p.name} added to cart`); }}>{p.available < 1 ? 'Out of stock' : 'Add to cart'}</button>
    <button className="link-button" onClick={async () => { await shop('DELETE', `/wishlist/${p.slug}`); load(); }}>Remove</button></li>)}</ul></>);
}

function WishlistButtonLive({ slug, locale }: { slug: string; locale: string }) {
  const { me, enabled } = useShop(); const [saved, setSaved] = useState(false);
  if (!enabled) return null;
  if (!me) return <Link className="link-button" href={`/${locale}/account/login?next=/${locale}/collection/${slug}`}>Sign in to save to wishlist</Link>;
  return <button type="button" className="link-button" aria-pressed={saved} onClick={async () => { if (saved) await shop('DELETE', `/wishlist/${slug}`); else await shop('POST', '/wishlist', { slug }); setSaved(!saved); }}>
    {saved ? 'Saved to wishlist' : 'Save to wishlist'}</button>;
}

/** Static GitHub Pages preview: no server to send to (see lib/site-mode). */
export function WishlistButton({ name, price, ...props }: Parameters<typeof WishlistButtonLive>[0] & { name: string; price: string }) {
  return STATIC_SITE ? <DemoWishlistButton slug={props.slug} name={name} price={price} /> : <WishlistButtonLive {...props} />;
}
