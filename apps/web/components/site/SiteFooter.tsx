import Link from 'next/link';
import type { Messages } from '@/lib/i18n';
import type { Site } from '@/lib/api';
import { Monogram } from './Wordmark';
import { SubscribeForm } from '../forms/SubscribeForm';

export function SiteFooter({ locale, m, site }: { locale: string; m: Messages; site: Site }) {
  const L = (p: string) => `/${locale}${p}`;
  return (
    <footer className="site-footer on-dark">
      <div className="wrap">
        <div className="footer-grid">
          <div>
            <Monogram size={44} title="HONEISH" />
            <p style={{ marginTop: '1rem', maxWidth: '28ch' }}>{m.meta.tagline}</p>
          </div>
          <nav aria-labelledby="f-explore"><h2 id="f-explore">{m.footer.explore}</h2><ul>
            <li><Link href={L('/collection')}>{m.nav.collection}</Link></li>
            <li><Link href={L('/showroom')}>{m.nav.showroom}</Link></li>
            <li><Link href={L('/lab-reports')}>{m.nav.labReports}</Link></li>
            <li><Link href={L('/journal')}>{m.nav.journal}</Link></li>
          </ul></nav>
          <nav aria-labelledby="f-company"><h2 id="f-company">{m.footer.company}</h2><ul>
            <li><Link href={L('/story')}>{m.nav.story}</Link></li>
            <li><Link href={L('/b2b')}>{m.nav.b2b}</Link></li>
            <li><Link href={L('/careers')}>{m.nav.careers}</Link></li>
            <li><Link href={L('/contact')}>{m.nav.contact}</Link></li>
            <li><Link href={L('/support')}>{m.nav.support}</Link></li>
            {site.contact.email && <li><a href={`mailto:${site.contact.email}`}>{site.contact.email}</a></li>}
          </ul></nav>
          <nav aria-labelledby="f-legal"><h2 id="f-legal">{m.footer.legal}</h2><ul>
            <li><Link href={L('/legal/privacy-policy')}>Privacy Notice</Link></li>
            <li><Link href={L('/legal/terms-of-use')}>Terms of Use</Link></li>
            <li><Link href={L('/legal/cookie-notice')}>Cookies & Analytics</Link></li>
            <li><Link href={L('/legal/grievance-redressal')}>Grievance Redressal</Link></li>
            <li><Link href={L('/legal/disclaimer')}>Product Information</Link></li>
          </ul></nav>
          <div><h2>{m.footer.newsletter}</h2><p>{m.footer.newsletterText}</p><SubscribeForm locale={locale} t={{ ...m.footer, email: m.form.email, consent: m.form.consentMarketing, error: m.common.error }} /></div>
        </div>
        <div className="footer-base"><span>{m.footer.rights.replace('{year}', String(new Date().getFullYear()))}</span><span>{m.footer.conceptNote}</span></div>
      </div>
    </footer>
  );
}
