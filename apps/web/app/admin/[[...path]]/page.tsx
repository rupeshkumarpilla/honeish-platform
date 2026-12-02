import { AdminApp } from '@/components/admin/AdminApp';
export const dynamic = 'force-dynamic';
export default async function AdminPage({ params }: { params: Promise<{ path?: string[] }> }) {
  const { path } = await params;
  return <AdminApp path={path ?? []} />;
}
