'use client';
import Link from 'next/link';
import { useCallback, useEffect, useRef, useState } from 'react';
import { AdminError, get, onReauth, postA, setCsrf, type Session } from '@/lib/admin/api';
import { Monogram } from '../site/Wordmark';
import { Icon } from '../icons/Icon';
import * as S from './Sections';
import * as C from './Commerce';
import { PackingSlip } from './PackingSlip';
import { Executive, GlobalSearch } from './Insights';

type NavItem = { path: string; label: string; cap?: string[]; group: string; icon?: string };
const NAV: NavItem[] = [
  { path: '', label: 'Dashboard', icon: 'dashboard', group: 'Overview', cap: ['dashboard.view'] },
  { path: 'orders', label: 'Orders', icon: 'basket', group: 'Commerce', cap: ['orders.view'] },
  { path: 'customers', label: 'Customers', icon: 'users', group: 'Commerce', cap: ['customers.view'] },
  { path: 'inventory', label: 'Inventory', icon: 'box', group: 'Commerce', cap: ['inventory.view'] },
  { path: 'sales', label: 'Sales', icon: 'chart', group: 'Commerce', cap: ['orders.view'] },
  { path: 'coupons', label: 'Coupons', icon: 'gift', group: 'Commerce', cap: ['coupons.manage'] },
  { path: 'mailbox', label: 'Customer messages', icon: 'mail', group: 'Commerce', cap: ['customers.view'] },
  { path: 'crm', label: 'CRM & enquiries', icon: 'users', group: 'Customers', cap: ['crm.view'] },
  { path: 'support', label: 'Support', icon: 'lifebuoy', group: 'Customers', cap: ['support.manage'] },
  { path: 'products', label: 'Products & prices', icon: 'honey', group: 'Catalogue', cap: ['products.edit'] },
  { path: 'quality', label: 'Batches & lab reports', icon: 'flask', group: 'Catalogue', cap: ['quality.manage'] },
  { path: 'assets', label: 'Digital assets', icon: 'image', group: 'Catalogue', cap: ['assets.manage'] },
  { path: 'content', label: 'Content & journal', icon: 'pen', group: 'Publishing', cap: ['content.edit'] },
  { path: 'seo', label: 'SEO & GEO', icon: 'search', group: 'Publishing', cap: ['seo.manage'] },
  { path: 'marketing', label: 'Marketing', icon: 'megaphone', group: 'Growth', cap: ['marketing.manage'] },
  { path: 'analytics', label: 'Analytics & BI', icon: 'chart', group: 'Growth', cap: ['analytics.view', 'bi.operations', 'bi.finance'] },
  { path: 'careers', label: 'Careers', icon: 'sprout', group: 'People', cap: ['careers.manage'] },
  { path: 'sync', label: 'ERPNext sync', icon: 'refresh', group: 'System', cap: ['sync.manage'] },
  { path: 'settings', label: 'Settings', icon: 'gear', group: 'System', cap: ['settings.manage'] },
  { path: 'security', label: 'Security & audit', icon: 'shield', group: 'System' },
];

export function AdminApp({ path }: { path: string[] }) {
  const [session, setSession] = useState<Session | null | undefined>(undefined);
  const [reauth, setReauth] = useState<((ok: boolean) => void) | null>(null);
  const load = useCallback(async () => {
    try { const s = await get<Session>('/auth/session'); setCsrf(s.csrf_token); setSession(s); }
    catch { setSession(null); }
  }, []);
  // eslint-disable-next-line react-hooks/set-state-in-effect -- session bootstrap
  useEffect(() => { load(); }, [load]);
  useEffect(() => { onReauth(() => new Promise<boolean>((resolve) => setReauth(() => resolve))); }, []);
  if (session === undefined) return <p style={{ padding: '2rem' }}>Loading…</p>;
  if (session === null) return <Login onDone={load} />;
  const section = path[0] ?? '';
  if (section === 'print' && path[1] === 'packing' && path[2]) return <PackingSlip number={decodeURIComponent(path[2])} />;
  const visible = NAV.filter((n) => !n.cap || n.cap.some((c) => session.capabilities.includes(c)));
  const current = visible.find((n) => n.path === section);
  const groups = [...new Set(visible.map((n) => n.group))];
  const view = !current ? <p className="notice">This section is not available for your roles. Roles are assigned in ERPNext.</p>
    : section === '' ? <Executive session={session} /> : section === 'orders' ? <C.Orders session={session} /> : section === 'customers' ? <C.Customers />
    : section === 'inventory' ? <C.Inventory /> : section === 'sales' ? <C.Sales /> : section === 'coupons' ? <C.Coupons /> : section === 'mailbox' ? <C.Mailbox /> : section === 'crm' ? <S.Crm /> : section === 'support' ? <S.Support /> : section === 'products' ? <S.Products />
    : section === 'quality' ? <S.Quality /> : section === 'assets' ? <S.Assets /> : section === 'content' ? <S.Content /> : section === 'seo' ? <S.Seo />
    : section === 'marketing' ? <S.Marketing /> : section === 'analytics' ? <S.Analytics session={session} /> : section === 'careers' ? <S.Careers />
    : section === 'sync' ? <S.Sync /> : section === 'settings' ? <S.Settings /> : <S.Security session={session} />;
  return (
    <div className="shell">
      <aside className="side">
        <Link className="brand" href="/admin"><Monogram size={26} />HONEISH</Link>
        <nav aria-label="Admin">{groups.map((g) => <div key={g}><p>{g}</p>{visible.filter((n) => n.group === g).map((n) =>
          <Link key={n.path} href={`/admin${n.path ? `/${n.path}` : ''}`} aria-current={n.path === section ? 'page' : undefined}><Icon name={n.icon ?? 'hex'} className="nav-icon" />{n.label}</Link>)}</div>)}</nav>
        <div style={{ padding: '1.5rem 0.6rem 0', fontSize: '0.85rem' }}>
          <div>{session.user.name}</div><div style={{ color: '#B9C4B5' }}>{session.user.email}</div>
          <button className="btn ghost" style={{ color: '#F5EEDF', marginTop: 8 }} onClick={async () => { await postA('/auth/logout'); setCsrf(null); setSession(null); }}>Sign out</button>
          <p><Link href="/en" style={{ color: '#F5EEDF' }}>View website</Link></p>
        </div>
      </aside>
      <main className="main" id="main"><GlobalSearch />{view}</main>
      {reauth && <Reauth done={(ok) => { reauth(ok); setReauth(null); }} />}
    </div>
  );
}

function Login({ onDone }: { onDone: () => void }) {
  const [err, setErr] = useState(''); const [needOtp, setNeedOtp] = useState(false); const [busy, setBusy] = useState(false);
  return (
    <div className="login">
      <form onSubmit={async (e) => {
        e.preventDefault(); const fd = new FormData(e.currentTarget); setBusy(true); setErr('');
        try { const s = await postA<Session>('/auth/login', { email: fd.get('email'), password: fd.get('password'), otp: fd.get('otp') || null }); setCsrf(s.csrf_token); onDone(); }
        catch (x) { setErr(x instanceof AdminError && x.status === 429 ? 'Too many attempts. Wait a few minutes.' : 'Email, password or code is incorrect.'); setNeedOtp(true); }
        finally { setBusy(false); }
      }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: '1.2rem' }}><Monogram size={34} /><h1 style={{ margin: 0, fontSize: '1.6rem' }}>HONEISH Admin</h1></div>
        <div className="form">
          <div className="field"><label htmlFor="em">Email</label><input id="em" name="email" type="email" autoComplete="username" required autoFocus /></div>
          <div className="field"><label htmlFor="pw">Password</label><input id="pw" name="password" type="password" autoComplete="current-password" required /></div>
          {needOtp && <div className="field"><label htmlFor="otp">Authenticator code (if enabled)</label><input id="otp" name="otp" inputMode="numeric" autoComplete="one-time-code" /></div>}
          {err && <p className="notice bad" role="alert">{err}</p>}
          <button className="btn" disabled={busy}>{busy ? 'Signing in…' : 'Sign in'}</button>
          <p style={{ fontSize: '0.82rem', color: 'var(--ink-soft)' }}>Access and roles are managed in ERPNext.</p>
        </div>
      </form>
    </div>
  );
}

function Reauth({ done }: { done: (ok: boolean) => void }) {
  const [err, setErr] = useState(''); const input = useRef<HTMLInputElement>(null);
  useEffect(() => input.current?.focus(), []);
  return (
    <div className="modal" role="dialog" aria-modal="true" aria-labelledby="reauth-h" onKeyDown={(e) => e.key === 'Escape' && done(false)}>
      <form className="form" onSubmit={async (e) => {
        e.preventDefault(); const fd = new FormData(e.currentTarget);
        try { await postA('/auth/reauth', { password: fd.get('password'), otp: fd.get('otp') || null }); done(true); } catch { setErr('Password or code is incorrect.'); }
      }}>
        <h2 id="reauth-h">Confirm it&apos;s you</h2><p>This is a privileged action. Enter your password to continue for the next 15 minutes.</p>
        <div className="field"><label htmlFor="ra-pw">Password</label><input ref={input} id="ra-pw" name="password" type="password" autoComplete="current-password" required /></div>
        <div className="field"><label htmlFor="ra-otp">Authenticator code (if enabled)</label><input id="ra-otp" name="otp" inputMode="numeric" /></div>
        {err && <p className="notice bad" role="alert">{err}</p>}
        <div className="row"><button className="btn">Confirm</button><button type="button" className="btn ghost" onClick={() => done(false)}>Cancel</button></div>
      </form>
    </div>
  );
}
