import type { Metadata } from 'next';
import { cookies } from 'next/headers';

import { getAttendanceModes, getWorkshops } from '@/api/events.api';
import { getAddonHoldings, getParticipations } from '@/api/participation.api';
import { getProfile, isProfileComplete } from '@/api/profile.api';
import { RegisterForm } from '@/app/dashboard/register/_components/RegisterForm';
import { withAuth } from '@/lib/auth-guard';
import { CURRENT_EDITION } from '@/lib/editions';
import { REFERRAL_COOKIE, REFERRAL_PARAM, normalizeReferralCode } from '@/lib/referral';

export const metadata: Metadata = { title: 'Registration' };

export default async function RegisterPage({ searchParams }: PageProps<'/dashboard/register'>) {
  // The link's own code first: proxy.ts sets the cookie on this same response, so this request does not carry it yet.
  const linkCode = (await searchParams)[REFERRAL_PARAM];
  const referralCode =
    normalizeReferralCode(typeof linkCode === 'string' ? linkCode : undefined) ||
    normalizeReferralCode((await cookies()).get(REFERRAL_COOKIE)?.value);

  const [participations, heldAddons, workshops, modes, profile] = await withAuth(
    () =>
      Promise.all([
        getParticipations(),
        getAddonHoldings(),
        getWorkshops(CURRENT_EDITION.eventId, { cache: 'no-store' }),
        getAttendanceModes(CURRENT_EDITION.eventId),
        getProfile(),
      ]),
    '/dashboard/register',
  );

  return (
    <RegisterForm
      modes={modes}
      workshops={workshops}
      paidPlanIds={participations.map((participation) => participation.planId)}
      heldAddons={heldAddons}
      nationalCode={profile.nationalCode}
      isProfileComplete={isProfileComplete(profile)}
      initialReferralCode={referralCode}
    />
  );
}
