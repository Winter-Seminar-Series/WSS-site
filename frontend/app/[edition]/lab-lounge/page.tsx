import type { Metadata } from 'next';

import { editionStaticParams, resolveEdition } from '@/lib/edition-route';
import { editionPageMetadata } from '@/lib/metadata';

import { LabLoungeDetails } from './_components/LabLoungeDetails';

export const generateStaticParams = editionStaticParams();

export async function generateMetadata({ params }: PageProps<'/[edition]/lab-lounge'>): Promise<Metadata> {
  const edition = await resolveEdition(params, 'lab-lounge');
  return editionPageMetadata(
    edition,
    'Lab Lounge',
    'Meet research labs in person at Sharif University of Technology on December 17, 2026: their topics, projects and ways to join them.',
    '/lab-lounge',
  );
}

export default async function LabLoungePage({ params }: PageProps<'/[edition]/lab-lounge'>) {
  await resolveEdition(params, 'lab-lounge');
  return <LabLoungeDetails />;
}
