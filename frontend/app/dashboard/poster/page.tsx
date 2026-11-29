import type { Metadata } from 'next';

import { getLabBrochure } from '@/api/lab-lounge.api';
import { getPosterUrl } from '@/api/poster-session.api';
import { getProfile, isProfileComplete } from '@/api/profile.api';
import { withAuth } from '@/lib/auth-guard';
import { REGISTRATION } from '@/lib/dashboard';
import { CURRENT_EDITION } from '@/lib/editions';
import { Alert } from '@/ui/Alert';

import { LabBrochureForm } from './_components/LabBrochureForm';
import { PosterForm } from './_components/PosterForm';

export const metadata: Metadata = { title: 'Posters' };

export default async function PosterDashboardPage() {
  const [profile, posterUrl, brochure] = await withAuth(
    () => Promise.all([getProfile(), getPosterUrl(CURRENT_EDITION.eventId), getLabBrochure(CURRENT_EDITION.eventId)]),
    '/dashboard/poster',
  );

  return (
    <div className="flex flex-col gap-5 md:gap-6">
      {!isProfileComplete(profile) && <Alert tone="warning">Please complete your profile information first.</Alert>}
      <PosterForm currentUrl={posterUrl} open={REGISTRATION.posterSubmissionOpen} />
      <LabBrochureForm current={brochure} open={REGISTRATION.labBrochureSubmissionOpen} />
    </div>
  );
}
