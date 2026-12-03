'use client';
import { useEffect, useState } from 'react';
import { get } from '@/lib/admin/api';
import { Monogram } from '../site/Wordmark';

type Slip = { number: string; placed_at: string; ship_to: Record<string, string | null>; shipping_method: string; notes: string | null;
  lines: { sku: string; name: string; quantity: number }[]; is_demo: boolean };

/** Printable packing slip (no prices). Opens in its own tab from the order drawer. */
export function PackingSlip({ number }: { number: string }) {
  const [s, setS] = useState<Slip | null>(null); const [e, setE] = useState('');
  useEffect(() => { get<Slip>(`/orders/${encodeURIComponent(number)}/packing-slip`).then(setS).catch((x: Error) => setE(x.message)); }, [number]);
  if (e) return <p className="notice bad" role="alert">{e}</p>;
  if (!s) return <p style={{ padding: '2rem' }}>Loading…</p>;
  const a = s.ship_to;
  return (<main className="slip" id="main">
    <header><Monogram size={30} /><h1>HONEISH · Packing slip</h1>{s.is_demo && <span className="pill">DEMO</span>}</header>
    <p><b>Order</b> {s.number} · {new Date(s.placed_at).toLocaleDateString('en-IN', { dateStyle: 'medium' })} · {s.shipping_method}</p>
    <h2>Ship to</h2><address>{[a.name, a.line1, a.line2, `${a.city ?? ''} ${a.postal_code ?? ''}`, a.state, a.country, a.phone].filter(Boolean).join('\n')}</address>
    <table className="grid"><thead><tr><th>SKU</th><th>Product</th><th>Qty</th><th>Packed</th></tr></thead>
      <tbody>{s.lines.map((l) => <tr key={l.sku}><td><code>{l.sku}</code></td><td>{l.name}</td><td>{l.quantity}</td><td aria-label="tick when packed">☐</td></tr>)}</tbody></table>
    {s.notes && <p><b>Customer note:</b> {s.notes}</p>}
    <p className="no-print"><button className="btn" onClick={() => window.print()}>Print</button></p>
  </main>);
}
