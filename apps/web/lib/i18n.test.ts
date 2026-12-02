import { describe, expect, it } from 'vitest';
import { getMessages, isLocale } from './i18n';
import { interpolate } from './format';
import { TIERS } from './quality';

describe('i18n', () => {
  it('falls back to English and keeps arrays intact', async () => {
    const te = await getMessages('te');
    expect(Array.isArray(te.b2b.segments)).toBe(true);
    expect(te.nav.story).toBe('Our Story');
    expect(isLocale('xx')).toBe(false);
  });
  it('never claims certification or invents contact details in copy', async () => {
    const m = JSON.stringify(await getMessages('en')).toLowerCase();
    for (const banned of ['certified organic', 'fssai approved', 'award-winning', '100% pure', 'farmers we partner', 'since 19']) expect(m).not.toContain(banned);
  });
  it('the brand is spelled HONEISH', async () => {
    const m = JSON.stringify(await getMessages('en'));
    expect(m).not.toMatch(/HONIESH|Honiesh|Honeish\b/);
  });
});

describe('helpers', () => {
  it('interpolates', () => expect(interpolate('{n} products', { n: 3 })).toBe('3 products'));
  it('light tier still renders 3D (never off)', () => {
    expect(TIERS.light.lod).toBe('lite');
    expect(TIERS.light.bees).toBeGreaterThan(0);
  });
});
