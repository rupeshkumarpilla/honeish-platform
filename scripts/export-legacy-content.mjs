// One-off migration: exports draft articles from the previous site into the API seed file (as drafts).
import { writeFileSync } from 'node:fs';
const OLD = process.argv[2];
const { JOURNAL_ARTICLES } = await import(`${OLD}/src/data/editorial.js`);
const md = (a) => a.body.map((s) => [`## ${s.heading}`, ...(s.paragraphs ?? []), ...(s.bullets?.length ? [s.bullets.map((b) => `- ${b}`).join('\n')] : [])].join('\n\n')).join('\n\n');
const articles = JOURNAL_ARTICLES.map((a) => ({
  slug: a.slug, title: a.title, category: a.category, excerpt: a.summary, body: md(a),
  sources: (a.sources ?? []).map((s) => ({ title: s.title ?? s.label ?? s.name, url: s.url })),
}));
writeFileSync('services/api/seed/legacy-articles.json', JSON.stringify(articles, null, 2));
console.log(`exported ${articles.length} articles`);
