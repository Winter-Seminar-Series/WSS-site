import type { Metadata } from 'next';
import { notFound } from 'next/navigation';

import { SubEventPage } from '@/components/events/SubEventViews';
import { resolveEdition } from '@/lib/edition-route';
import { noStaticParams, parseId, subEventMetadata } from '@/lib/metadata';

// Seconds; keep equal to PUBLIC_REVALIDATE_SECONDS (services/http.ts). Route config must be a literal.
export const revalidate = 60;

export const generateStaticParams = noStaticParams;

export async function generateMetadata({ params }: PageProps<'/[edition]/round-tables/[id]'>): Promise<Metadata> {
  return subEventMetadata(await resolveEdition(params, 'round-tables'), 'round-table', (await params).id);
}

export default async function Page({ params }: PageProps<'/[edition]/round-tables/[id]'>) {
  const edition = await resolveEdition(params, 'round-tables');
  const id = parseId((await params).id);
  if (!id) notFound();
  return <SubEventPage edition={edition} kind="round-table" id={id} />;
}
