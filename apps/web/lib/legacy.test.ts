import { describe, expect, it } from 'vitest';
import { legacyRedirect } from './legacy';

describe('legacy redirects', () => {
  it.each([
    ['/Website-for-testing-/', '/en'],
    ['/Website-for-testing-/about/', '/en/story'],
    ['/Website-for-testing-/products/', '/en/collection'],
    ['/Website-for-testing-/products/portion-packs/', '/en/collection?format=portion-packs'],
    ['/Website-for-testing-/products/glass-jars/original-honey/1-litre/', '/en/collection/original-honey-glass-jars-1-l'],
    ['/Website-for-testing-/products/glass-jars/lemon-honey/250-g/', '/en/collection/lemon-honey-glass-jars-250-g'],
    ['/Website-for-testing-/products/honey-sticks/ginger-honey/', '/en/collection/ginger-honey-honey-sticks'],
    ['/Website-for-testing-/flavours/cardamom-honey/', '/en/flavours'],
    ['/Website-for-testing-/journal/what-are-honey-sticks/', '/en/journal/what-are-honey-sticks'],
    ['/Website-for-testing-/case-studies/', '/en/b2b'],
    ['/Website-for-testing-/login/', '/admin'],
    ['/about', '/en/story'],
    ['/products/glass-jars/ginger-honey/500-g', '/en/collection/ginger-honey-glass-jars-500-g'],
  ])('%s → %s', (from, to) => expect(legacyRedirect(from)).toBe(to));
  it('leaves current paths alone', () => {
    expect(legacyRedirect('/collection')).toBeNull();
    expect(legacyRedirect('/journal')).toBeNull();
  });
});

import { renderKey } from './catalogue';
describe('render keys', () => {
  it('survive slug edits', () => {
    expect(renderKey({ slug: 'ginger-honey' })).toBe('ginger');
    expect(renderKey({ slug: 'OG Honey', name: 'Original' })).toBe('original');
    expect(renderKey({ slug: 'mystery', name: 'Mystery' })).toBe('original');
  });
});
