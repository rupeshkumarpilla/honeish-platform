'use client';
import { useEffect } from 'react';
import { track } from '@/lib/client';
export function TrackView({ name, props }: { name: 'product_view' | 'batch_lookup'; props: Record<string, string> }) {
  // eslint-disable-next-line react-hooks/exhaustive-deps
  useEffect(() => { track(name, props); }, []);
  return null;
}
