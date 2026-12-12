import type { Metadata } from 'next';
import { cookies } from 'next/headers';

import { getAttendanceModes, getWorkshops } from '@/api/events.api';
import { getModeChangeOptions, getModeChanges } from '@/api/mode-change.api';
import { getAddonHoldings, getParticipations } from '@/api/participation.api';
import { getProfile, isProfileComplete } from '@/api/profile.api';
import { ModeChangeHistory } from '@/app/dashboard/register/_components/ModeChangeHistory';
import { ModeChangeNotice } from '@/app/dashboard/register/_components/ModeChangeNotice';
import { ModeChangeOptions } from '@/app/dashboard/register/_components/ModeChangeOptions';
import { RegisterForm } from '@/app/dashboard/register/_components/RegisterForm';
import { withAuth } from '@/lib/auth-guard';
import { isLunchAddOn } from '@/lib/dashboard';
import { CURRENT_EDITION } from '@/lib/editions';
import { MODE_CHANGE_PARAM, parseOutcome } from '@/lib/mode-change';
import { REFERRAL_COOKIE, REFERRAL_PARAM, normalizeReferralCode } from '@/lib/referral';

export const metadata: Metadata = { title: 'Registration' };

export default async function RegisterPage({ searchParams }: PageProps<'/dashboard/register'>) {
  // The link's own code first: proxy.ts sets the cookie on this same response, so this request does not carry it yet.
  const query = await searchParams;
  const linkCode = query[REFERRAL_PARAM];
  const outcome = parseOutcome(query[MODE_CHANGE_PARAM]);
  const referralCode =
    normalizeReferralCode(typeof linkCode === 'string' ? linkCode : undefined) ||
    normalizeReferralCode((await cookies()).get(REFERRAL_COOKIE)?.value);

  const [participations, heldAddons, workshops, modes, profile, changes] = await withAuth(
    () =>
      Promise.all([
        getParticipations(),
        getAddonHoldings(),
        getWorkshops(CURRENT_EDITION.eventId, { cache: 'no-store' }),
        getAttendanceModes(CURRENT_EDITION.eventId),
        getProfile(),
        getModeChanges(),
      ]),
    '/dashboard/register',
  );

  const planIds = new Set(participations.map((participation) => participation.planId));
  const paidMode = modes.find((mode) => planIds.has(mode.id)) ?? null;
  // Priced only once registered: each quote is a rate-limited call. Lunch was a mode in older editions, not a target.
  const targets = paidMode ? modes.filter((mode) => mode !== paidMode && !isLunchAddOn(mode.name)) : [];
  const options = await withAuth(() => getModeChangeOptions(targets.map((mode) => mode.id)), '/dashboard/register');
  const planNames = new Map(modes.map((mode) => [mode.id, mode.name]));

  return (
    <RegisterForm
      modes={modes}
      workshops={workshops}
      paidPlanIds={participations.map((participation) => participation.planId)}
      heldAddons={heldAddons}
      nationalCode={profile.nationalCode}
      isProfileComplete={isProfileComplete(profile)}
      initialReferralCode={referralCode}
      notice={
        outcome && (
          <ModeChangeNotice
            outcome={outcome}
            latest={changes[0] ?? null}
            modeName={paidMode?.name ?? null}
            needsNationalCode={Boolean(paidMode?.isNationalCodeRequired && !profile.nationalCode)}
          />
        )
      }
      modeChange={
        paidMode && (
          <>
            <ModeChangeOptions
              currentMode={paidMode}
              modes={modes}
              options={options}
              heldAddons={heldAddons}
              defaultAccountHolder={`${profile.firstName} ${profile.lastName}`.trim()}
            />
            <ModeChangeHistory changes={changes} planNames={planNames} />
          </>
        )
      }
    />
  );
}
