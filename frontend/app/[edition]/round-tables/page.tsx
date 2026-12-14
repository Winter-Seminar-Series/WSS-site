import type { Metadata } from 'next';

import { SubEventList } from '@/components/events/SubEventViews';
import { editionStaticParams, resolveEdition } from '@/lib/edition-route';
import { subEventListMetadata } from '@/lib/metadata';

// Seconds; keep equal to PUBLIC_REVALIDATE_SECONDS (services/http.ts). Route config must be a literal.
export const revalidate = 60;

export const generateStaticParams = editionStaticParams();

export async function generateMetadata({ params }: PageProps<'/[edition]/round-tables'>): Promise<Metadata> {
  return subEventListMetadata(await resolveEdition(params, 'round-tables'), 'round-table');
}

export default async function Page({ params }: PageProps<'/[edition]/round-tables'>) {
  return <SubEventList edition={await resolveEdition(params, 'round-tables')} kind="round-table" />;
}
