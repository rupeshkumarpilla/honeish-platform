import type { Metadata, Viewport } from 'next';
import { Bodoni_Moda, Hanken_Grotesk } from 'next/font/google';
import type { ReactNode } from 'react';
import './admin.css';

const display = Bodoni_Moda({ subsets: ['latin'], variable: '--f-display', display: 'swap' });
const text = Hanken_Grotesk({ subsets: ['latin'], variable: '--f-text', display: 'swap' });

export const metadata: Metadata = { title: { default: 'HONEISH Admin', template: '%s | HONEISH Admin' }, robots: { index: false, follow: false } };
export const viewport: Viewport = { themeColor: '#172B23' };

export default function AdminLayout({ children }: { children: ReactNode }) {
  return <html lang="en" className={`${display.variable} ${text.variable}`}><body className="admin">{children}</body></html>;
}
