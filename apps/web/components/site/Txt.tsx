import { Fragment } from 'react';
import { Icon } from '@/components/icons/Icon';

/** Renders copy with ":icon:" tokens as brand icons (decorative, hidden from assistive tech). */
export function Txt({ children }: { children: string }) {
  const parts = children.split(/:([a-z][a-z-]*):/g);
  return <>{parts.map((p, i) => (i % 2 === 1 ? <Icon key={i} name={p} className="inline-icon" /> : <Fragment key={i}>{p}</Fragment>))}</>;
}
