import Link from 'next/link';
import en from '@/messages/en.json';
import { Txt } from '@/components/site/Txt';

export default function NotFound() {
  const m = en.notFound;
  return (
    <div className="wrap page-head" style={{ minHeight: '60svh' }}>
      <h1 style={{ fontSize: 'var(--step-4)' }}><Txt>{m.title}</Txt></h1>
      <p className="lede muted">{m.body}</p>
      <div className="actions"><Link className="button" href="/en"><Txt>{m.home}</Txt></Link><Link className="button secondary" href="/en/collection">{en.nav.collection}</Link></div>
    </div>
  );
}
