import type { Metadata } from 'next';
import { apiOr, type Product } from '@/lib/api';
import { getMessages } from '@/lib/i18n';
import { modelFor } from '@/lib/catalogue';
import { Showroom } from '@/components/three/Showroom';

export async function generateMetadata({ params }: { params: Promise<{ locale: string }> }): Promise<Metadata> {
  const { locale } = await params; const m = await getMessages(locale);
  return { title: m.showroom.title, description: m.showroom.lede, alternates: { canonical: `/${locale}/showroom` } };
}

export default async function ShowroomPage({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params; const m = await getMessages(locale);
  const all = await apiOr<{ items: Product[] }>(`/products?locale=${locale}`, { items: [] });
  // One piece per flavour × format keeps the room readable (500 g stands in for the jar sizes).
  const pieces = all.items.filter((p) => !p.size_label || p.size_label === '500 g')
    .map((p) => ({ slug: p.slug, name: p.name, model: modelFor(p), flavour: p.flavour.slug, size: p.size_label }));
  return <Showroom pieces={pieces} locale={locale} t={{ ...m.showroom, concept: m.common.concept }} />;
}
