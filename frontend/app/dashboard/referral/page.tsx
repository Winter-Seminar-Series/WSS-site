import type { Metadata } from 'next';

import { getReferral } from '@/api/referral.api';
import { ReferralPanel } from '@/app/dashboard/referral/_components/ReferralPanel';
import { withAuth } from '@/lib/auth-guard';
import { CURRENT_EDITION } from '@/lib/editions';

export const metadata: Metadata = { title: 'Referral' };

export default async function ReferralPage() {
  const referral = await withAuth(getReferral, '/dashboard/referral');

  return <ReferralPanel referral={referral} editionLabel={CURRENT_EDITION.label} />;
}
