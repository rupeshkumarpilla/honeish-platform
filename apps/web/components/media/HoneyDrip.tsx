/** Decorative honey edge between a dark section and the light page below (pure SVG, scales to any width). */
export function HoneyDrip({ className }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 1440 90" preserveAspectRatio="none" aria-hidden="true" focusable="false">
      <defs>
        <linearGradient id="drip" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#172B23" />
          <stop offset="1" stopColor="#1F342A" />
        </linearGradient>
      </defs>
      <path fill="url(#drip)" d="M0 0h1440v26c-46 0-58 10-74 10s-20-10-58-10-44 34-60 34-14-34-52-34H1004c-28 0-30 52-50 52s-20-52-52-52H700c-36 0-36 22-58 22s-22-22-58-22H360c-30 0-34 40-54 40s-22-40-58-40H120C82 26 70 40 52 40S30 26 0 26Z" />
    </svg>
  );
}
