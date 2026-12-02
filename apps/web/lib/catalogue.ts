import type { Product } from './api';
import type { ModelKey } from '@/components/three/ProductModel';

export const modelFor = (p: Pick<Product, 'family'>): ModelKey => (p.family.model_key as ModelKey) || 'jar';
export const stillFor = (p: Pick<Product, 'family' | 'flavour'>) => `/renders/${modelFor(p)}-${p.flavour.slug.replace('-honey', '')}.webp`;
