import type { Product } from './api';

export type ModelKey = 'snapcard' | 'jar' | 'stick-tube' | 'portion-box';
export const TURN_FRAMES = 16;
export const modelFor = (p: Pick<Product, 'family'>): ModelKey => (p.family.model_key as ModelKey) || 'jar';
/** Flavours that have rendered image sets. A flavour whose slug was edited falls back to its name, then to original,
    so admin edits never make product images disappear. */
export const RENDER_KEYS = ['original', 'ginger', 'lemon', 'cinnamon', 'cardamom'] as const;
export function renderKey(f: { slug: string; name?: string }): string {
  const fromSlug = f.slug.toLowerCase().replace(/-honey$/, '');
  if ((RENDER_KEYS as readonly string[]).includes(fromSlug)) return fromSlug;
  const fromName = (f.name ?? '').toLowerCase().split(/\s+/)[0];
  return (RENDER_KEYS as readonly string[]).includes(fromName) ? fromName : 'original';
}
/** Pre-rendered turntable frame (photoreal concept render, transparent background). */
export const frameFor = (model: ModelKey, key: string, n: number) =>
  `/renders/site/spin/${model}-${key}-${String(n).padStart(2, '0')}.webp`;
export const stillFor = (p: Pick<Product, 'family' | 'flavour'>) => frameFor(modelFor(p), renderKey(p.flavour), 1);
/** Relative display scale for jar sizes. Illustrative only, not packaging dimensions. */
export const SIZE_SCALE: Record<string, number> = { '250 g': 0.82, '500 g': 0.94, '1 L': 1 };
/** The flat SnapCard renders with more air around it than the jar or boxes: show it at a comparable presence. */
export const MODEL_SCALE: Partial<Record<ModelKey, number>> = { snapcard: 1.35 };
export const displayScale = (p: Pick<Product, 'family' | 'size_label'>) => (SIZE_SCALE[p.size_label ?? ''] ?? 1) * (MODEL_SCALE[modelFor(p)] ?? 1);
