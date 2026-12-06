import { CURRENT_EDITION } from '@/lib/editions';
import { httpGet } from '@/services/http';
import type { ReferralResponse } from '@/types/participant.api.type';
import type { Referral } from '@/types/participant.type';

/** The participant's referral code (the API creates it on first use) and how many people used it this edition. */
export async function getReferral(): Promise<Referral> {
  const response = await httpGet<ReferralResponse>(`/referral/${CURRENT_EDITION.eventId}/`, { auth: true });
  return { code: response.code, referredCount: response.referred_count };
}
