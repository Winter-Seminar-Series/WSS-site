import type { Metadata } from 'next';
import { notFound } from 'next/navigation';

import { SubEventPage } from '@/components/events/SubEventViews';
import { resolveEdition } from '@/lib/edition-route';
import { noStaticParams, parseId, subEventMetadata } from '@/lib/metadata';

// Seconds; keep equal to PUBLIC_REVALIDATE_SECONDS (services/http.ts). Route config must be a literal.
export const revalidate = 60;

export const generateStaticParams = noStaticParams;

export async function generateMetadata({ params }: PageProps<'/[edition]/seminars/[id]'>): Promise<Metadata> {
  return subEventMetadata(await resolveEdition(params, 'seminars'), 'seminar', (await params).id);
}

export default async function Page({ params }: PageProps<'/[edition]/seminars/[id]'>) {
  const edition = await resolveEdition(params, 'seminars');
  const id = parseId((await params).id);
  if (!id) notFound();
  return <SubEventPage edition={edition} kind="seminar" id={id} />;
}
