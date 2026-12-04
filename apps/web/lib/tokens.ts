/** Copy can carry icon tokens like ":bee:" (no longer drawn by <Txt>) and "*accent*" emphasis. Tokens, emphasis marks
    and any stray emoji are removed for page titles, meta tags and aria-labels. */
export const TOKEN_RE = /:([a-z][a-z-]*):/g;
const EMOJI = /\p{Extended_Pictographic}\uFE0F?/gu;
export const plain = (s: string) => s.replace(TOKEN_RE, '').replace(EMOJI, '').replace(/\*/g, '').replace(/\s{2,}/g, ' ').trim();

export const FLAVOUR_ICON: Record<string, string> = {
  'original-honey': 'drop', 'ginger-honey': 'ginger', 'lemon-honey': 'lemon', 'cinnamon-honey': 'cinnamon', 'cardamom-honey': 'cardamom',
};
/** Flavour icon by slug, falling back to the flavour name (slugs can be edited in the admin). */
export function flavourIcon(f: { slug: string; name?: string }): string {
  if (FLAVOUR_ICON[f.slug]) return FLAVOUR_ICON[f.slug];
  const n = (f.name ?? '').toLowerCase();
  return Object.entries(FLAVOUR_ICON).find(([k]) => k.startsWith(n))?.[1] ?? 'drop';
}
export const FORMAT_ICON: Record<string, string> = { 'glass-jars': 'jar', 'honey-sticks': 'sticks', 'portion-packs': 'box' };

/** Display label for schema.org-style codes, e.g. FULL_TIME → "Full time" (the code itself stays in structured data). */
export const codeLabel = (code: string) => {
  const s = code.replace(/_/g, ' ').trim().toLowerCase();
  return s.charAt(0).toUpperCase() + s.slice(1);
};
