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
