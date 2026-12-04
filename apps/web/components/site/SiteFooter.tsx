import Link from 'next/link';
import type { Messages } from '@/lib/i18n';
import type { Site } from '@/lib/api';
import { Monogram } from './Wordmark';
import { SubscribeForm } from '../forms/SubscribeForm';
import { Txt } from '@/components/site/Txt';

export function SiteFooter({ locale, m, site }: { locale: string; m: Messages; site: Site }) {
  const L = (p: string) => `/${locale}${p}`;
  return (
    <footer className="site-footer">
      <div className="wrap">
        <div className="footer-grid">
          <div>
            <Monogram size={96} title="HONEISH" />
            <p style={{ marginTop: '1rem', maxWidth: '28ch' }}><Txt>{m.meta.tagline}</Txt></p>
          </div>
          <nav aria-labelledby="f-explore"><h2 id="f-explore"><Txt>{m.footer.explore}</Txt></h2><ul>
            <li><Link href={L('/collection')}><Txt>{m.nav.collection}</Txt></Link></li>
            <li><Link href={L('/flavours')}><Txt>{m.nav.flavours}</Txt></Link></li>
            <li><Link href={L('/lab-reports')}><Txt>{m.nav.labReports}</Txt></Link></li>
            <li><Link href={L('/journal')}><Txt>{m.nav.journal}</Txt></Link></li>
          </ul></nav>
          <nav aria-labelledby="f-company"><h2 id="f-company"><Txt>{m.footer.company}</Txt></h2><ul>
            <li><Link href={L('/story')}><Txt>{m.nav.story}</Txt></Link></li>
            <li><Link href={L('/b2b')}>{m.nav.b2b}</Link></li>
            <li><Link href={L('/careers')}><Txt>{m.nav.careers}</Txt></Link></li>
            <li><Link href={L('/contact')}><Txt>{m.nav.contact}</Txt></Link></li>
            <li><Link href={L('/support')}><Txt>{m.nav.support}</Txt></Link></li>
            {site.contact.email && <li><a href={`mailto:${site.contact.email}`}>{site.contact.email}</a></li>}
          </ul></nav>
          <nav aria-labelledby="f-legal"><h2 id="f-legal"><Txt>{m.footer.legal}</Txt></h2><ul>
            <li><Link href={L('/legal/privacy-policy')}>Privacy Notice</Link></li>
            <li><Link href={L('/legal/terms-of-use')}>Terms of Use</Link></li>
            <li><Link href={L('/legal/cookie-notice')}>Cookies & Analytics</Link></li>
            <li><Link href={L('/legal/grievance-redressal')}>Grievance Redressal</Link></li>
            <li><Link href={L('/legal/disclaimer')}>Product Information</Link></li>
          </ul></nav>
          <div><h2><Txt>{m.footer.newsletter}</Txt></h2><p>{m.footer.newsletterText}</p><SubscribeForm locale={locale} t={{ ...m.footer, email: m.form.email, consent: m.form.consentMarketing, error: m.common.error }} /></div>
        </div>
        <div className="footer-base"><span><Txt>{m.footer.rights.replace('{year}', String(new Date().getFullYear()))}</Txt></span><span>{m.footer.conceptNote}</span></div>
      </div>
      <p className="footer-huge" aria-hidden="true">HONEISH</p>
    </footer>
  );
}
