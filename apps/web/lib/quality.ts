/** Device/network-aware 3D quality. Never "off": phones get a lighter but still real 3D scene. */
export type Tier = 'high' | 'balanced' | 'light';
export const TIER_KEY = 'honeish_3d_quality';

export type TierSettings = { dpr: [number, number]; lod: 'hero' | 'lite'; transmission: boolean; shadows: boolean; bees: number; reflections: boolean; antialias: boolean };
export const TIERS: Record<Tier, TierSettings> = {
  high: { dpr: [1, 2], lod: 'hero', transmission: true, shadows: true, bees: 6, reflections: true, antialias: true },
  balanced: { dpr: [1, 1.5], lod: 'hero', transmission: false, shadows: true, bees: 4, reflections: false, antialias: true },
  light: { dpr: [0.75, 1], lod: 'lite', transmission: false, shadows: false, bees: 2, reflections: false, antialias: false },
};

export function webglAvailable(): boolean {
  try {
    const c = document.createElement('canvas');
    return !!(c.getContext('webgl2') || c.getContext('webgl'));
  } catch { return false; }
}

export function detectTier(): Tier {
  if (typeof window === 'undefined') return 'balanced';
  try {
    const saved = localStorage.getItem(TIER_KEY);
    if (saved === 'high' || saved === 'balanced' || saved === 'light') return saved;
  } catch { /* ignore */ }
  const nav = navigator as Navigator & { deviceMemory?: number; connection?: { saveData?: boolean; effectiveType?: string } };
  if (nav.connection?.saveData || /(^|-)2g|3g/.test(nav.connection?.effectiveType ?? '')) return 'light';
  const mem = nav.deviceMemory ?? 8;
  const cores = nav.hardwareConcurrency ?? 4;
  const mobile = matchMedia('(pointer: coarse)').matches;
  let gpu = '';
  try {
    const gl = document.createElement('canvas').getContext('webgl');
    const ext = gl?.getExtension('WEBGL_debug_renderer_info');
    gpu = ext && gl ? String(gl.getParameter(ext.UNMASKED_RENDERER_WEBGL)) : '';
  } catch { /* ignore */ }
  if (/swiftshader|llvmpipe|software/i.test(gpu) || mem <= 2 || cores <= 2) return 'light';
  if (mobile) return mem >= 6 && /apple|adreno \(tm\) (7|8)/i.test(gpu) ? 'balanced' : 'light';
  if (/apple m|rtx|radeon rx|arc a|geforce/i.test(gpu) && mem >= 8) return 'high';
  return 'balanced';
}

export function prefersReducedMotion(): boolean {
  return typeof window !== 'undefined' && matchMedia('(prefers-reduced-motion: reduce)').matches;
}
