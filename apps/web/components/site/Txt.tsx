import { Fragment } from 'react';

/** Renders copy. ":icon:" tokens in the messages are decorative and no longer drawn (Apiary Paper direction: no
 *  icon after every heading or button); "*word*" sets one italic accent, used in the hero title. */
export function Txt({ children }: { children: string }) {
  const parts = children.replace(/\s*:[a-z][a-z-]*:\s*/g, ' ').trim().split(/\*([^*]+)\*/g);
  return <>{parts.map((p, i) => (i % 2 === 1 ? <em key={i} className="accent">{p}</em> : <Fragment key={i}>{p}</Fragment>))}</>;
}
