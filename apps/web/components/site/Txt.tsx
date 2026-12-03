import { Fragment } from 'react';
import { EMOJI_RE } from '@/lib/emoji';

/** Renders text with any emoji wrapped as decoration (aria-hidden), so assistive tech reads only the words. */
export function Txt({ children }: { children: string }) {
  const parts = children.split(EMOJI_RE);
  return <>{parts.map((p, i) => (i % 2 === 1 ? <span key={i} className="emoji" aria-hidden="true">{p}</span> : <Fragment key={i}>{p}</Fragment>))}</>;
}
