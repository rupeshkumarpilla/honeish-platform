import Link from 'next/link';
import en from '@/messages/en.json';

export default function NotFound() {
  const m = en.notFound;
  return (
    <div className="wrap page-head" style={{ minHeight: '60svh' }}>
      <h1 style={{ fontSize: 'var(--step-4)' }}>{m.title}</h1>
      <p className="lede muted">{m.body}</p>
      <div className="actions"><Link className="button" href="/en">{m.home}</Link><Link className="button secondary" href="/en/collection">{en.nav.collection}</Link></div>
    </div>
  );
}
