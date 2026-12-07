import type { Metadata } from 'next';

import { editionStaticParams, resolveEdition } from '@/lib/edition-route';
import { editionPageMetadata } from '@/lib/metadata';

import { AmbassadorsDetails } from './_components/AmbassadorsDetails';

export const generateStaticParams = editionStaticParams();

export async function generateMetadata({ params }: PageProps<'/[edition]/referral'>): Promise<Metadata> {
  const edition = await resolveEdition(params, 'referral');
  return editionPageMetadata(
    edition,
    'WSS Ambassadors',
    'Invite friends to the 11th Winter Seminar Series with your referral code and earn 30% to 50% of the full registration fee for every online registration.',
    '/referral',
  );
}

export default async function ReferralProgramPage({ params }: PageProps<'/[edition]/referral'>) {
  await resolveEdition(params, 'referral');
  return <AmbassadorsDetails />;
}
