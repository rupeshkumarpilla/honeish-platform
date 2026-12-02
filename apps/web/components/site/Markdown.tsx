import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';

/** Safe Markdown: raw HTML is never rendered (no rehype-raw), so CMS content cannot inject scripts. */
export function Markdown({ children }: { children: string }) {
  return (
    <ReactMarkdown remarkPlugins={[remarkGfm]} skipHtml components={{
      a: ({ href, children: c }) => {
        const external = href?.startsWith('http');
        return <a href={href} {...(external ? { rel: 'noopener noreferrer', target: '_blank' } : {})}>{c}</a>;
      },
      img: ({ src, alt }) => (typeof src === 'string' && (src.startsWith('/media/') || src.startsWith('/')) ? <img src={src} alt={alt ?? ''} loading="lazy" decoding="async" /> : null),
    }}>{children}</ReactMarkdown>
  );
}
