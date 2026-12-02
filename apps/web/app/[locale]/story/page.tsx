import type { Metadata } from 'next';
import { getMessages } from '@/lib/i18n';
import { HoneyDrip } from '@/components/media/HoneyDrip';

export async function generateMetadata({ params }: { params: Promise<{ locale: string }> }): Promise<Metadata> {
  const m = await getMessages((await params).locale);
  return { title: m.story.title, description: m.story.lede, alternates: { canonical: `/${(await params).locale}/story` } };
}

export default async function StoryPage({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  const m = await getMessages(locale);
  return (
    <>
      <section className="on-dark" style={{ position: 'relative', overflow: 'hidden' }}>
        <div className="wrap page-head story-hero">
          <div><h1>{m.story.title}</h1><p className="lede muted">{m.story.lede}</p></div>
          <img src="/renders/site/spin/jar-original-01.webp" alt="" width={720} height={720} />
        </div>
        <HoneyDrip className="honey-drip" />
      </section>
      <section className="wrap section">
        {m.story.sections.map((s) => (
          <article className="story-band" key={s.title}>
            <h2>{s.title}</h2>
            <p className="lede" style={{ maxWidth: '46ch' }}>{s.body}</p>
          </article>
        ))}
      </section>
      <section className="on-dark section">
        <div className="wrap">
          <h2>{m.story.values.title}</h2>
          <dl className="values">{m.story.values.items.map((v) => <div key={v.name}><dt>{v.name}</dt><dd>{v.text}</dd></div>)}</dl>
          <p className="muted" style={{ marginTop: 'var(--space-5)', maxWidth: '60ch', fontSize: 'var(--step--1)' }}>{m.story.note}</p>
        </div>
      </section>
    </>
  );
}
