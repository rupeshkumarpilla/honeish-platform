/** HONEISH mark: the owner's honeycomb H with honey drips and a bee perched on the right, cut out of the reference
 *  image by assets/brand/cutout_logo.py → public/brand/honeish-logo.webp (full) and honeish-mark.webp (H only). */
const LOGO = { src: '/brand/honeish-logo.webp', ratio: 0.758 };
const MARK = { src: '/brand/honeish-mark.webp', ratio: 0.969 };

export function Monogram({ size = 30, title, compact }: { size?: number; title?: string; compact?: boolean }) {
  const { src, ratio } = compact ? MARK : LOGO;
  return (
    <img src={src} width={Math.round(size * ratio)} height={size} alt={title ?? ''} aria-hidden={title ? undefined : true} decoding="async" style={{ display: 'block', flex: 'none' }} />
  );
}

export function Wordmark({ className }: { className?: string }) {
  return (
    <span className={className} style={{ display: 'inline-flex', alignItems: 'center', gap: '0.55rem' }}>
      <Monogram size={46} />
      <span className="wm-text" translate="no" style={{ fontFamily: 'var(--font-display)', fontSize: '1.32rem', letterSpacing: '0.24em', fontWeight: 500, lineHeight: 1 }}>HONEISH</span>
    </span>
  );
}
