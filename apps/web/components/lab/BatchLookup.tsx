'use client';
import { useRouter } from 'next/navigation';
import { useEffect, useRef, useState } from 'react';
import { track } from '@/lib/client';
import { Txt } from '@/components/site/Txt';
import { STATIC_SITE } from '@/lib/site-mode';
import { StaticNotice } from '@/components/site/StaticNotice';

type T = { batchLabel: string; lookup: string; scan: string; stopScan: string; scanUnsupported: string };

/** Batch lookup by number or QR. Uses the native BarcodeDetector where available, otherwise jsQR (lazy-loaded). */
function BatchLookupLive({ locale, t, initial }: { locale: string; t: T; initial?: string }) {
  const router = useRouter();
  const [value, setValue] = useState(initial ?? '');
  const [scanning, setScanning] = useState(false);
  const [note, setNote] = useState('');
  const video = useRef<HTMLVideoElement>(null);
  const stream = useRef<MediaStream | null>(null);

  const go = (raw: string) => {
    const text = raw.trim();
    const m = text.match(/\/trace\/([A-Za-z0-9_-]{6,32})/);
    if (m) { router.push(`/${locale}/trace/${m[1]}`); return; }
    if (text) { track('batch_lookup', { via: scanning ? 'qr' : 'form' }); router.push(`/${locale}/lab-reports?batch=${encodeURIComponent(text)}`); }
  };
  const stop = () => { stream.current?.getTracks().forEach((tr) => tr.stop()); stream.current = null; setScanning(false); };
  useEffect(() => () => stop(), []);

  async function start() {
    if (!navigator.mediaDevices?.getUserMedia) { setNote(t.scanUnsupported); return; }
    try {
      stream.current = await navigator.mediaDevices.getUserMedia({ video: { facingMode: 'environment' } });
    } catch { setNote(t.scanUnsupported); return; }
    setScanning(true);
    requestAnimationFrame(async () => {
      const v = video.current; if (!v || !stream.current) return;
      v.srcObject = stream.current; await v.play();
      const Detector = (window as unknown as { BarcodeDetector?: new (o: { formats: string[] }) => { detect: (s: HTMLVideoElement) => Promise<{ rawValue: string }[]> } }).BarcodeDetector;
      const detector = Detector ? new Detector({ formats: ['qr_code'] }) : null;
      const jsQR = detector ? null : (await import('jsqr')).default;
      const canvas = document.createElement('canvas'); const ctx = canvas.getContext('2d', { willReadFrequently: true });
      const tick = async () => {
        if (!stream.current || !v.videoWidth) { if (stream.current) requestAnimationFrame(tick); return; }
        let found: string | null = null;
        if (detector) { const r = await detector.detect(v).catch(() => []); found = r[0]?.rawValue ?? null; }
        else if (jsQR && ctx) {
          canvas.width = v.videoWidth; canvas.height = v.videoHeight; ctx.drawImage(v, 0, 0);
          found = jsQR(ctx.getImageData(0, 0, canvas.width, canvas.height).data, canvas.width, canvas.height)?.data ?? null;
        }
        if (found) { stop(); go(found); } else requestAnimationFrame(tick);
      };
      tick();
    });
  }

  return (
    <div>
      <form className="form" role="search" onSubmit={(e) => { e.preventDefault(); go(value); }} style={{ maxWidth: '34rem' }}>
        <div className="field"><label htmlFor="batch">{t.batchLabel}</label>
          <input id="batch" name="batch" value={value} onChange={(e) => setValue(e.target.value)} autoComplete="off" autoCapitalize="characters" spellCheck={false} maxLength={140} required /></div>
        <div className="actions" style={{ marginTop: 0 }}>
          <button className="button"><Txt>{t.lookup}</Txt></button>
          <button type="button" className="button secondary" onClick={scanning ? stop : start} aria-pressed={scanning}><Txt>{scanning ? t.stopScan : t.scan}</Txt></button>
        </div>
      </form>
      {note && <p role="status" className="notice" style={{ marginTop: '1rem' }}>{note}</p>}
      {scanning && <div className="scanner" style={{ marginTop: '1rem' }}><video ref={video} playsInline muted aria-label={t.scan} /></div>}
    </div>
  );
}

/** Static GitHub Pages preview: no server to send to (see lib/site-mode). */
export function BatchLookup(props: Parameters<typeof BatchLookupLive>[0]) {
  return STATIC_SITE ? <StaticNotice kind="lookup" /> : <BatchLookupLive {...props} />;
}
