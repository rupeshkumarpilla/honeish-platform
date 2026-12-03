/** Emoji helpers. Emojis are decoration: hidden from screen readers and removed from page titles / meta tags. */
export const EMOJI_RE = /(\p{Extended_Pictographic}(?:️|‍\p{Extended_Pictographic})*️?)/gu;
export const plain = (s: string) => s.replace(EMOJI_RE, '').replace(/\s{2,}/g, ' ').trim();

export const FLAVOUR_EMOJI: Record<string, string> = {
  'original-honey': '🍯', 'ginger-honey': '🫚', 'lemon-honey': '🍋', 'cinnamon-honey': '🍂', 'cardamom-honey': '🌿',
};
export const FORMAT_EMOJI: Record<string, string> = { 'glass-jars': '🫙', 'honey-sticks': '🥢', 'portion-packs': '📦' };
