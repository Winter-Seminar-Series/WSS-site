import { Ticket } from 'lucide-react';
import type { Metadata } from 'next';

import { getAcceptedPosters, getPosterBallot, getPosterSubmission } from '@/api/poster-session.api';
import { getProfile, isProfileComplete } from '@/api/profile.api';
import { withAuth } from '@/lib/auth-guard';
import { REGISTRATION } from '@/lib/dashboard';
import { CURRENT_EDITION } from '@/lib/editions';
import { Alert } from '@/ui/Alert';
import { LinkButton } from '@/ui/Button';
import { EmptyPanel } from '@/ui/Panel';

import { PosterForm } from './_components/PosterForm';
import { PosterVoting } from './_components/PosterVoting';

export const metadata: Metadata = { title: 'Poster Session' };

async function loadUpload() {
  if (!REGISTRATION.posterUploadVisible) return null;
  const [profile, submission] = await Promise.all([getProfile(), getPosterSubmission(CURRENT_EDITION.eventId)]);
  return { profileComplete: isProfileComplete(profile), submission };
}

export default async function PosterDashboardPage() {
  const [posters, ballot, upload] = await withAuth(
    () =>
      Promise.all([
        getAcceptedPosters(CURRENT_EDITION.eventId),
        getPosterBallot(CURRENT_EDITION.eventId),
        loadUpload(),
      ]),
    '/dashboard/poster',
  );

  return (
    <div className="flex flex-col gap-5 md:gap-6">
      {posters && ballot ? (
        // Keyed by the saved votes, so the checkboxes start from them again after every save.
        <PosterVoting key={ballot.posters.join()} posters={posters} ballot={ballot} />
      ) : (
        <EmptyPanel
          Icon={Ticket}
          title="Register to see the posters"
          action={<LinkButton href="/dashboard/register">Register for the {CURRENT_EDITION.label}</LinkButton>}
        >
          The accepted posters, and the vote for the best of them, are open to participants of the{' '}
          {CURRENT_EDITION.label}.
        </EmptyPanel>
      )}
      {upload && (
        <>
          {!upload.profileComplete && <Alert tone="warning">Please complete your profile information first.</Alert>}
          <PosterForm current={upload.submission} open={REGISTRATION.posterSubmissionOpen} />
        </>
      )}
    </div>
  );
}
