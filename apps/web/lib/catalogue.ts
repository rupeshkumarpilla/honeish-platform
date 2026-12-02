import type { Product } from './api';

export type ModelKey = 'jar' | 'stick-tube' | 'portion-box';
export const TURN_FRAMES = 16;
export const modelFor = (p: Pick<Product, 'family'>): ModelKey => (p.family.model_key as ModelKey) || 'jar';
const flavourKey = (slug: string) => slug.replace('-honey', '');
/** Pre-rendered turntable frame (photoreal concept render, transparent background). */
export const frameFor = (model: ModelKey, flavourSlug: string, n: number) =>
  `/renders/site/spin/${model}-${flavourKey(flavourSlug)}-${String(n).padStart(2, '0')}.webp`;
export const stillFor = (p: Pick<Product, 'family' | 'flavour'>) => frameFor(modelFor(p), p.flavour.slug, 1);
/** Relative display scale for jar sizes. Illustrative only, not packaging dimensions. */
export const SIZE_SCALE: Record<string, number> = { '250 g': 0.82, '500 g': 0.94, '1 L': 1 };
