import Link from 'next/link';
import type { BatchInfo } from '@/lib/api';
import type { Messages } from '@/lib/i18n';
import { fmtDate } from '@/lib/format';
import { Txt } from '@/components/site/Txt';

export function BatchView({ b, m, locale, headingLevel = 2 }: { b: BatchInfo; m: Messages; locale: string; headingLevel?: 1 | 2 }) {
  const H = headingLevel === 1 ? 'h1' : 'h2';
  const l = m.lab;
  return (
    <article className="batch-card" aria-labelledby={`batch-${b.batch_no}`}>
      <H id={`batch-${b.batch_no}`} style={{ fontSize: 'var(--step-3)' }}>{b.batch_no}</H>
      {b.product && <p><Link href={`/${locale}/collection/${b.product.slug}`}>{b.product.name}</Link></p>}
      <dl className="spec">
        {b.manufactured_on && <><dt><Txt>{l.manufactured}</Txt></dt><dd>{fmtDate(b.manufactured_on, locale)}</dd></>}
        {b.expires_on && <><dt><Txt>{l.expires}</Txt></dt><dd>{fmtDate(b.expires_on, locale)}</dd></>}
      </dl>
      {b.note && <p>{b.note}</p>}
      <h3><Txt>{l.reports}</Txt></h3>
      {b.reports.length === 0 ? <p className="muted">{l.noReports}</p> : b.reports.map((r) => (
        <section key={r.report_number} style={{ marginBottom: 'var(--space-3)' }}>
          <dl className="spec">
            <dt><Txt>{l.laboratory}</Txt></dt><dd>{r.laboratory}</dd>
            <dt><Txt>{l.reportNumber}</Txt></dt><dd>{r.report_number}</dd>
            {r.issued_on && <><dt><Txt>{l.issued}</Txt></dt><dd>{fmtDate(r.issued_on, locale)}</dd></>}
          </dl>
          {r.summary && <p>{r.summary}</p>}
          {r.results.length > 0 && (
            <div className="table-wrap"><table className="data">
              <caption className="visually-hidden">{l.reports}: {r.report_number}</caption>
              <thead><tr><th scope="col">{l.parameter}</th><th scope="col">{l.result}</th><th scope="col">{l.unit}</th><th scope="col">{l.method}</th></tr></thead>
              <tbody>{r.results.map((x, i) => <tr key={i}><th scope="row">{x.parameter}</th><td>{x.result}</td><td>{x.unit ?? ''}</td><td>{x.method ?? ''}</td></tr>)}</tbody>
            </table></div>
          )}
          {r.pdf_url && <p><a href={r.pdf_url} target="_blank" rel="noopener">{l.download}</a></p>}
        </section>
      ))}
      {b.inspections.length > 0 && (<>
        <h3><Txt>{l.inspections}</Txt></h3>
        <div className="table-wrap"><table className="data"><thead><tr><th scope="col">{l.date}</th><th scope="col">{m.collection.format}</th><th scope="col">{l.status}</th></tr></thead>
          <tbody>{b.inspections.map((q, i) => <tr key={i}><td>{fmtDate(q.date, locale)}</td><td>{q.type}</td><td>{q.status}</td></tr>)}</tbody></table></div>
      </>)}
    </article>
  );
}
