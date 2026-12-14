import type { Metadata } from 'next';

import { SubEventList } from '@/components/events/SubEventViews';
import { editionStaticParams, resolveEdition } from '@/lib/edition-route';
import { subEventListMetadata } from '@/lib/metadata';

// Seconds; keep equal to PUBLIC_REVALIDATE_SECONDS (services/http.ts). Route config must be a literal.
export const revalidate = 60;

export const generateStaticParams = editionStaticParams();

export async function generateMetadata({ params }: PageProps<'/[edition]/seminars'>): Promise<Metadata> {
  return subEventListMetadata(await resolveEdition(params, 'seminars'), 'seminar');
}

export default async function Page({ params }: PageProps<'/[edition]/seminars'>) {
  return <SubEventList edition={await resolveEdition(params, 'seminars')} kind="seminar" />;
}
