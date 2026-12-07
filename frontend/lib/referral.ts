import { SITE_URL } from '@/lib/site';

/**
 * Referral links (`/dashboard/register?ref=CODE`) usually reach someone who is signed out, so the code has to survive
 * the login redirect, sign-up and the profile form. `proxy.ts` keeps it in this cookie; the registration page reads it.
 */
export const REFERRAL_COOKIE = 'wss-ref';
export const REFERRAL_PARAM = 'ref';
export const REFERRAL_COOKIE_MAX_AGE_SECONDS = 30 * 24 * 3600;

/** A plausible code, upper-cased, or '' for anything else, so a crafted link cannot plant arbitrary text. */
export function normalizeReferralCode(value: string | null | undefined): string {
  const code = (value ?? '').trim().toUpperCase();
  return /^[A-Z0-9]{4,20}$/.test(code) ? code : '';
}

export function referralLink(code: string): string {
  return `${SITE_URL}/dashboard/register?${REFERRAL_PARAM}=${encodeURIComponent(code)}`;
}

/**
 * Ambassador reward rate by number of successful online referrals (index 0 = one referral, the last = ten or more), on
 * a convex curve. The rate reached applies to every referral, on the full registration fee before any discount.
 */
export const AMBASSADOR_RATES = [30, 31, 32, 34, 36, 38, 41, 44, 47, 50] as const;

/** The reward rate in percent for a number of successful referrals; 0 before the first. */
export function ambassadorRate(referrals: number): number {
  if (referrals < 1) return 0;
  return AMBASSADOR_RATES[Math.min(referrals, AMBASSADOR_RATES.length) - 1];
}

/** The rate one more referral would reach, or undefined at the top rate. */
export function nextAmbassadorRate(referrals: number): number | undefined {
  return referrals < AMBASSADOR_RATES.length ? AMBASSADOR_RATES[Math.max(referrals, 0)] : undefined;
}

/** The total reward as a multiple of the full registration fee, e.g. 1.8 for five referrals at 36%. */
export function ambassadorRewardMultiple(referrals: number): number {
  return (referrals * ambassadorRate(referrals)) / 100;
}

/** "10+" for the last bar of the rate curve, which stands for ten or more referrals. */
export function referralCountLabel(referrals: number): string {
  return referrals >= AMBASSADOR_RATES.length ? `${AMBASSADOR_RATES.length}+` : String(referrals);
}
