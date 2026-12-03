/** HONEISH mark: a pointy-top hex cell whose H crossbar sags into a single drop — honey caught mid-pour. */
export function Monogram({ size = 30, title }: { size?: number; title?: string }) {
  return (
    <svg viewBox="0 0 48 54" width={size * 0.89} height={size} role={title ? 'img' : undefined} aria-hidden={title ? undefined : true} aria-label={title}>
      <path d="M24 2 45 14v26L24 52 3 40V14Z" fill="none" stroke="currentColor" strokeWidth="2.2" />
      <path d="M15 15v24M33 15v24" stroke="currentColor" strokeWidth="2.6" strokeLinecap="round" />
      <path d="M15 25c4 0 6 1.4 7.6 4.2.4.7.9 1 1.4 1s1-.3 1.4-1C27 26.4 29 25 33 25" fill="none" stroke="var(--amber, #E5AD32)" strokeWidth="2.6" strokeLinecap="round" />
      <path d="M24 31.5c1.6 2.3 2.4 3.9 2.4 5.1a2.4 2.4 0 0 1-4.8 0c0-1.2.8-2.8 2.4-5.1Z" fill="var(--amber, #E5AD32)" />
    </svg>
  );
}

export function Wordmark({ className }: { className?: string }) {
  return (
    <span className={className} style={{ display: 'inline-flex', alignItems: 'center', gap: '0.6rem' }}>
      <Monogram />
      <span style={{ fontFamily: 'var(--font-display)', fontSize: '1.32rem', letterSpacing: '0.24em', fontWeight: 500, lineHeight: 1 }}>HONEISH</span>
    </span>
  );
}
