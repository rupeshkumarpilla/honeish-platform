import { asset } from '@/lib/renders';
/** HONEISH mark: the owner's honeycomb H with honey drips and a bee perched on the right, cut out of the reference
 *  image by assets/brand/cutout_logo.py → public/brand/honeish-logo.webp (full) and honeish-mark.webp (H only). */
const LOGO = { src: asset('/brand/honeish-logo.webp'), ratio: 0.758 };
const MARK = { src: asset('/brand/honeish-mark.webp'), ratio: 0.969 };

export function Monogram({ size = 30, title, compact }: { size?: number; title?: string; compact?: boolean }) {
  const { src, ratio } = compact ? MARK : LOGO;
  return (
    <img src={src} width={Math.round(size * ratio)} height={size} alt={title ?? ''} aria-hidden={title ? undefined : true} decoding="async" style={{ display: 'block', flex: 'none' }} />
  );
}

/** Header wordmark: the honeycomb H logo IS the first letter, followed by "ONEISH" on the same baseline (owner,
 *  2026-12-04). The full name stays available to assistive tech and search through the link's label and title. */
export function Wordmark({ className }: { className?: string }) {
  return (
    <span className={`wm ${className ?? ''}`} title="HONEISH">
      <Monogram size={46} />
      <span className="wm-text" translate="no" aria-hidden="true">ONEISH</span>
    </span>
  );
}
