/** HONEISH icon set: 24px grid, 1.6px rounded stroke, drawn for this brand (jar, sticks, portion box, bee, dipper,
    hexagon, flavour glyphs). Decorative by default (aria-hidden); pass `label` when an icon carries meaning alone. */
import type { ReactNode } from 'react';

const P: Record<string, ReactNode> = {
  // brand & catalogue
  honey: <><rect x="6.5" y="4.5" width="11" height="3.5" rx="1" /><path d="M7 8v9.7A2.8 2.8 0 0 0 9.8 20.5h4.4a2.8 2.8 0 0 0 2.8-2.8V8" /><path d="M7 12.5h10" /></>,
  jar: <><rect x="7" y="4" width="10" height="3" rx="1" /><path d="M7.5 7v11a2.5 2.5 0 0 0 2.5 2.5h4a2.5 2.5 0 0 0 2.5-2.5V7" /><path d="M7.5 11.5h9M7.5 16h9" /></>,
  sticks: <><path d="M8 9.5h8v10a1.5 1.5 0 0 1-1.5 1.5h-5A1.5 1.5 0 0 1 8 19.5z" /><path d="M10 9.5V4M12 9.5V2.8M14 9.5V4.5" /><path d="M8 13h8" /></>,
  box: <><path d="M3.5 10h17v8.5A1.5 1.5 0 0 1 19 20H5a1.5 1.5 0 0 1-1.5-1.5z" /><path d="M3.5 10l3.5-5M20.5 10L17 5" /><path d="M7 13.5h2.5M10.8 13.5h2.4M14.5 13.5H17M7 16.5h2.5M10.8 16.5h2.4M14.5 16.5H17" /></>,
  bee: <><ellipse cx="12" cy="14.2" rx="4" ry="5.3" /><path d="M8.3 12.6h7.4M8.2 15.8h7.6" /><path d="M12 8.9C10.6 5.9 7.6 5 6.1 6.3S6.6 10 9.8 10.1" /><path d="M12 8.9c1.4-3 4.4-3.9 5.9-2.6s-.5 3.7-3.7 3.8" /><path d="M12 19.5v1.6" /></>,
  hex: <path d="M12 3l7.8 4.5v9L12 21l-7.8-4.5v-9z" />,
  dipper: <><path d="M14.6 9.4l6-6" /><ellipse cx="10" cy="14" rx="3.6" ry="5.2" transform="rotate(45 10 14)" /><path d="M6.6 13.3l4.1 4.1M8.4 11.2l4.4 4.4M10.6 9.6l3.8 3.8" /></>,
  drop: <path d="M12 3.5c3 4 5.5 7 5.5 10a5.5 5.5 0 0 1-11 0c0-3 2.5-6 5.5-10z" />,
  flower: <><circle cx="12" cy="12" r="2.2" />{[0, 60, 120, 180, 240, 300].map((r) => <ellipse key={r} cx="12" cy="6.4" rx="2" ry="3" transform={`rotate(${r} 12 12)`} />)}</>,
  ginger: <><path d="M4.5 16c1.5-1.4 3-1 4-2.5s.4-3.5 2-4.6 3 .1 4.1-1 1-2.6 2.6-2.6" /><path d="M8.8 13.4c.6 2 2.1 3 4.1 3M12.4 9c1.5.6 3.1.3 4.1-.5" /><path d="M4.5 16c-1.1 1.3-.6 3.1 1 3.6s3.1-.5 3-2.1" /></>,
  lemon: <><circle cx="12" cy="12" r="8.5" /><circle cx="12" cy="12" r="6" /><path d="M12 6v12M6.8 9l10.4 6M6.8 15l10.4-6" /></>,
  cinnamon: <><path d="M4.5 17.5l12-12" /><path d="M7.5 20l12-12" /><path d="M3.8 15.5l4.7 4.7M15.5 3.8l4.7 4.7" /></>,
  cardamom: <><path d="M6.5 19.5c-2-5.3 2-13.4 11-14.5-1 8.6-5.6 13.6-11 14.5z" /><path d="M6.5 19.5c3-3.2 6.2-7.3 8.3-12.6" /></>,
  // actions & content
  clipboard: <><rect x="5.5" y="4.5" width="13" height="16.5" rx="1.8" /><path d="M9 4.5V3.3h6v1.2" /><path d="M9 10h6M9 13.5h6M9 17h3.5" /></>,
  basket: <><path d="M3.5 10h17l-1.6 8.3a2 2 0 0 1-2 1.7H7.1a2 2 0 0 1-2-1.7z" /><path d="M8 10l3-5.5M16 10l-3-5.5" /><path d="M9.5 13.5v3M14.5 13.5v3" /></>,
  check: <path d="M5 12.5l4.5 4.5L19 7.5" />,
  'check-circle': <><circle cx="12" cy="12" r="8.5" /><path d="M8 12.3l2.8 2.8L16.2 9.5" /></>,
  search: <><circle cx="10.5" cy="10.5" r="6" /><path d="M15 15l5 5" /></>,
  flask: <><path d="M9.5 3.5h5M10.5 3.5v5.2L5.2 18a1.8 1.8 0 0 0 1.6 2.7h10.4a1.8 1.8 0 0 0 1.6-2.7l-5.3-9.3V3.5" /><path d="M7.4 14.5h9.2" /></>,
  pen: <><path d="M4 20l1-4.5L15.5 5a2.1 2.1 0 0 1 3 3L8 18.5z" /><path d="M13.5 7l3 3" /></>,
  mail: <><rect x="3.5" y="5.5" width="17" height="13" rx="1.6" /><path d="M4 7l8 6 8-6" /></>,
  sprout: <><path d="M12 21v-9" /><path d="M12 12c0-4 3-6.5 7.5-6.5 0 4.5-3 6.5-7.5 6.5z" /><path d="M12 14.5c0-3-2.4-5-6-5 0 3.4 2.4 5 6 5z" /></>,
  lifebuoy: <><circle cx="12" cy="12" r="8.5" /><circle cx="12" cy="12" r="3.5" /><path d="M5.9 5.9l3.6 3.6M14.5 14.5l3.6 3.6M18.1 5.9l-3.6 3.6M9.5 14.5l-3.6 3.6" /></>,
  question: <><circle cx="12" cy="12" r="8.5" /><path d="M9.6 9.5a2.5 2.5 0 1 1 3.6 2.3c-.8.4-1.2 1-1.2 1.8v.4" /><path d="M12 17h.01" /></>,
  chat: <><path d="M5 5h14a1.5 1.5 0 0 1 1.5 1.5v8A1.5 1.5 0 0 1 19 16h-9l-4.5 3.5V16H5a1.5 1.5 0 0 1-1.5-1.5v-8A1.5 1.5 0 0 1 5 5z" /><path d="M8 10.5h8" /></>,
  handshake: <><path d="M2.5 10.5L6 7l3.2 1.4" /><path d="M21.5 10.5L18 7l-4.6 1.2-3.8 3.4a1.3 1.3 0 0 0 1.8 1.9l2.4-1.9" /><path d="M6 7l-.5 6.5 4.8 4.6a1.4 1.4 0 0 0 2-.1l4.5-4.4L18 7" /></>,
  scales: <><path d="M12 4v16M7.5 20h9M5 7h14" /><path d="M5 7l-2.5 6a2.9 2.9 0 0 0 5 0zM19 7l-2.5 6a2.9 2.9 0 0 0 5 0z" /></>,
  hourglass: <><path d="M7 3.5h10M7 20.5h10" /><path d="M8 3.5c0 4.5 4 5.5 4 8.5s-4 4-4 8.5M16 3.5c0 4.5-4 5.5-4 8.5s4 4 4 8.5" /></>,
  layers: <><path d="M12 4l8.5 4.5L12 13 3.5 8.5z" /><path d="M3.5 12.5L12 17l8.5-4.5M3.5 16.5L12 21l8.5-4.5" /></>,
  camera: <><path d="M4 8h3l1.5-2.5h7L17 8h3a1 1 0 0 1 1 1v9.5a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1V9a1 1 0 0 1 1-1z" /><circle cx="12" cy="13.5" r="3.5" /></>,
  qr: <><rect x="4" y="4" width="6" height="6" rx=".8" /><rect x="14" y="4" width="6" height="6" rx=".8" /><rect x="4" y="14" width="6" height="6" rx=".8" /><path d="M14 14h2v2h-2zM18 18h2v2h-2zM14 18.5h2M18.5 14h1.5" /></>,
  document: <><path d="M6.5 3.5h7.5l4 4v13h-11.5z" /><path d="M14 3.5v4h4M9 12h6M9 15.5h6" /></>,
  refresh: <><path d="M19.5 8.5A8 8 0 0 0 5 7.5M4.5 15.5A8 8 0 0 0 19 16.5" /><path d="M5 3.5v4h4M19 20.5v-4h-4" /></>,
  briefcase: <><rect x="3.5" y="7.5" width="17" height="12" rx="1.6" /><path d="M9 7.5v-2h6v2M3.5 12.5h17" /></>,
  sun: <><circle cx="12" cy="12" r="4" /><path d="M12 2.5v2M12 19.5v2M2.5 12h2M19.5 12h2M5.3 5.3l1.4 1.4M17.3 17.3l1.4 1.4M5.3 18.7l1.4-1.4M17.3 6.7l1.4-1.4" /></>,
  heart: <path d="M12 19.5s-7.5-4.3-7.5-9.5A4 4 0 0 1 12 7.6 4 4 0 0 1 19.5 10c0 5.2-7.5 9.5-7.5 9.5z" />,
  eye: <><path d="M2.5 12S6 5.5 12 5.5 21.5 12 21.5 12 18 18.5 12 18.5 2.5 12 2.5 12z" /><circle cx="12" cy="12" r="3" /></>,
  unlock: <><rect x="5" y="10.5" width="14" height="10" rx="1.6" /><path d="M8 10.5v-3a4 4 0 0 1 7.6-1.7" /><path d="M12 14.5V17" /></>,
  truck: <><path d="M2.5 6.5h11v10h-11zM13.5 10h4l3 3.2v3.3h-7z" /><circle cx="6.5" cy="17.5" r="1.8" /><circle cx="17" cy="17.5" r="1.8" /></>,
  store: <><path d="M4 9l1.5-4.5h13L20 9" /><path d="M4 9h16v1.5a2.7 2.7 0 0 1-5.3 0 2.7 2.7 0 0 1-5.4 0A2.7 2.7 0 0 1 4 10.5z" /><path d="M5.5 13v7.5h13V13M10 20.5v-4h4v4" /></>,
  building: <><path d="M5 20.5v-16h14v16M3.5 20.5h17" /><path d="M9 8h2M13 8h2M9 11.5h2M13 11.5h2M9 15h2M13 15h2M10.5 20.5V18h3v2.5" /></>,
  gift: <><rect x="4" y="11" width="16" height="9.5" rx="1.2" /><path d="M3.5 8h17v3h-17zM12 8v12.5" /><path d="M12 8c-1-3-5-4-5-1.5S11 8 12 8zM12 8c1-3 5-4 5-1.5S13 8 12 8z" /></>,
  compass: <><circle cx="12" cy="12" r="8.5" /><path d="M15.5 8.5l-2 5-5 2 2-5z" /></>,
  home: <path d="M4 10.5L12 4l8 6.5V20a.5.5 0 0 1-.5.5H15v-6H9v6H4.5A.5.5 0 0 1 4 20z" />,
  // admin
  dashboard: <><rect x="3.5" y="3.5" width="7" height="8" rx="1.2" /><rect x="13.5" y="3.5" width="7" height="5" rx="1.2" /><rect x="3.5" y="14.5" width="7" height="6" rx="1.2" /><rect x="13.5" y="11.5" width="7" height="9" rx="1.2" /></>,
  users: <><circle cx="9" cy="8.5" r="3.2" /><path d="M3 19.5c.6-3.3 3-5 6-5s5.4 1.7 6 5" /><path d="M15.5 5.6a3 3 0 0 1 0 5.8M17.5 14.7c1.8.6 3 2.2 3.4 4.8" /></>,
  image: <><rect x="3.5" y="4.5" width="17" height="15" rx="1.6" /><circle cx="9" cy="10" r="1.8" /><path d="M4 18l5-5 3.5 3.5L15 14l5 4.5" /></>,
  megaphone: <><path d="M4 10v4h3l8 4.5v-13L7 10z" /><path d="M7 14l1.2 5h2.4L9.5 14" /><path d="M18 9.5a3.5 3.5 0 0 1 0 5" /></>,
  chart: <><path d="M4 20.5h16M4 20.5V4" /><path d="M7 16l4-4.5 3 3 5.5-6.5" /></>,
  gear: <><circle cx="12" cy="12" r="3" /><circle cx="12" cy="12" r="6.2" /><path d="M12 2.8v2.4M12 18.8v2.4M2.8 12h2.4M18.8 12h2.4M5.5 5.5l1.7 1.7M16.8 16.8l1.7 1.7M5.5 18.5l1.7-1.7M16.8 7.2l1.7-1.7" /></>,
  shield: <><path d="M12 3.5l7.5 2.8v5.5c0 4.6-3.2 7.6-7.5 8.7-4.3-1.1-7.5-4.1-7.5-8.7V6.3z" /><path d="M9 12l2.2 2.2L15.5 10" /></>,
};
export type IconName = keyof typeof P;
export const ICON_NAMES = Object.keys(P);

export function Icon({ name, size, label, className }: { name: string; size?: number | string; label?: string; className?: string }) {
  const body = P[name];
  if (!body) return null;
  return (
    <svg className={`icon${className ? ` ${className}` : ''}`} viewBox="0 0 24 24" width={size ?? '1em'} height={size ?? '1em'} fill="none" stroke="currentColor"
      strokeWidth={1.6} strokeLinecap="round" strokeLinejoin="round" role={label ? 'img' : undefined} aria-label={label} aria-hidden={label ? undefined : true} focusable="false">
      {body}
    </svg>
  );
}
