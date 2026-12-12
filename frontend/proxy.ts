import { sealData, unsealData } from 'iron-session';
import { NextResponse } from 'next/server';
import type { NextRequest } from 'next/server';

import { AUTH_HINT_COOKIE, authHintCookieOptions } from '@/lib/auth-hint';
import { jwtExpiresAt } from '@/lib/jwt';
import {
  REFERRAL_COOKIE,
  REFERRAL_COOKIE_MAX_AGE_SECONDS,
  REFERRAL_PARAM,
  normalizeReferralCode,
} from '@/lib/referral';
import { SITE_URL } from '@/lib/site';
import { API_BASE_URL } from '@/services/http';
import { SESSION_COOKIE, SESSION_TTL_SECONDS, sessionPassword } from '@/services/session';
import type { SessionData } from '@/services/session';
import type { TokenPairResponse } from '@/types/participant.api.type';

/*
 * Keeps the dashboard's access token fresh. Server Components cannot write cookies, so the 2-hour access token is
 * rotated here — before rendering — and the new session is forwarded to the page and to the browser in one go.
 */

// Refresh slightly early so a token never expires between this check and the API call it authorises.
const ACCESS_TOKEN_LEEWAY_MS = 60_000;
// The seal's TTL minus iron-session's 60s clock-skew margin, as getIronSession sets it.
const SESSION_MAX_AGE_SECONDS = SESSION_TTL_SECONDS - 60;

async function readSession(request: NextRequest): Promise<SessionData> {
  const sealed = request.cookies.get(SESSION_COOKIE)?.value;
  if (!sealed) return {};
  try {
    return await unsealData<SessionData>(sealed, { password: sessionPassword(), ttl: SESSION_TTL_SECONDS });
  } catch {
    return {};
  }
}

type Refresh =
  | { status: 'ok'; tokens: Partial<TokenPairResponse> }
  /** The API refused the refresh token: expired, blacklisted or revoked. The visitor really is signed out. */
  | { status: 'rejected' }
  /** The API could not be reached or failed. Says nothing about the session, so it must not end it. */
  | { status: 'unavailable' };

async function requestRefresh(refresh: string): Promise<Refresh> {
  try {
    const response = await fetch(`${API_BASE_URL}/sign-in/refresh/`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
      body: JSON.stringify({ refresh }),
      cache: 'no-store',
    });
    if (response.status === 400 || response.status === 401) return { status: 'rejected' };
    if (!response.ok) return { status: 'unavailable' };
    const tokens = (await response.json()) as Partial<TokenPairResponse>;
    return tokens.access ? { status: 'ok', tokens } : { status: 'unavailable' };
  } catch {
    return { status: 'unavailable' };
  }
}

/*
 * Django rotates the refresh token and blacklists the old one on every refresh. Once the access token expires, a page
 * view, its RSC prefetches and any Server Action arrive together, all carrying the same old refresh token: only the
 * first may use it, and every other one would be refused and sign the visitor out. So each refresh token is refreshed
 * once, and requests that still carry it (in flight together, or sent before the browser stored the new cookie) share
 * that result for a short while. One frontend process serves the site, so memory is the right place for it.
 */
const REFRESH_REUSE_MS = 2 * 60_000;
const refreshes = new Map<string, { result: Promise<Refresh>; startedAt: number }>();

function refreshTokens(refresh: string): Promise<Refresh> {
  const now = Date.now();
  for (const [token, entry] of refreshes) {
    if (now - entry.startedAt > REFRESH_REUSE_MS) refreshes.delete(token);
  }
  const existing = refreshes.get(refresh);
  if (existing) return existing.result;

  const result = requestRefresh(refresh).then((outcome) => {
    // Only a success is worth sharing; a failure is retried by the next request.
    if (outcome.status !== 'ok') refreshes.delete(refresh);
    return outcome;
  });
  refreshes.set(refresh, { result, startedAt: now });
  return result;
}

function signedOut(request: NextRequest): NextResponse {
  const isPageView = request.method === 'GET' && request.nextUrl.pathname.startsWith('/dashboard');
  const response = isPageView
    ? NextResponse.redirect(new URL(`/login?next=${encodeURIComponent(request.nextUrl.pathname)}`, SITE_URL))
    : NextResponse.next();
  response.cookies.delete(SESSION_COOKIE);
  response.cookies.delete(AUTH_HINT_COOKIE);
  return response;
}

/** Remembers a referral link's code on whatever response this is, including the redirect to log in. */
function rememberReferral(request: NextRequest, response: NextResponse): NextResponse {
  const code = normalizeReferralCode(request.nextUrl.searchParams.get(REFERRAL_PARAM));
  if (code) {
    response.cookies.set(REFERRAL_COOKIE, code, {
      httpOnly: true,
      secure: process.env.NODE_ENV === 'production',
      sameSite: 'lax',
      path: '/',
      maxAge: REFERRAL_COOKIE_MAX_AGE_SECONDS,
    });
  }
  return response;
}

export async function proxy(request: NextRequest): Promise<NextResponse> {
  return rememberReferral(request, await refreshSession(request));
}

async function refreshSession(request: NextRequest): Promise<NextResponse> {
  const session = await readSession(request);
  const now = Date.now();
  const expiresAt = session.expiresAt ?? 0;

  if (!session.refreshToken || expiresAt <= now) return signedOut(request);
  if (jwtExpiresAt(session.accessToken ?? '') - ACCESS_TOKEN_LEEWAY_MS > now) {
    // A session whose navbar hint has gone (cleared, or set to expire with an older refresh token) gets it back.
    return withAuthHint(request, NextResponse.next(), expiresAt);
  }

  const refresh = await refreshTokens(session.refreshToken);
  if (refresh.status === 'rejected') return signedOut(request);
  // The API is down or failing: keep the session. The page's own API calls decide what the visitor sees.
  if (refresh.status === 'unavailable') return NextResponse.next();

  const { tokens } = refresh;
  // ROTATE_REFRESH_TOKENS is on in Django, but fall back to the old refresh token if it ever is not.
  const refreshToken = tokens.refresh ?? session.refreshToken;
  const next: SessionData = {
    accessToken: tokens.access,
    refreshToken,
    expiresAt: tokens.refresh ? jwtExpiresAt(tokens.refresh) : expiresAt,
  };
  const sealed = await sealData(next, { password: sessionPassword(), ttl: SESSION_TTL_SECONDS });

  // Forward the fresh session to this render, then hand it to the browser.
  request.cookies.set(SESSION_COOKIE, sealed);
  const response = NextResponse.next({ request: { headers: request.headers } });
  response.cookies.set(SESSION_COOKIE, sealed, {
    httpOnly: true,
    secure: process.env.NODE_ENV === 'production',
    sameSite: 'lax',
    path: '/',
    maxAge: SESSION_MAX_AGE_SECONDS,
  });
  // The hint follows the session: set at sign-in to the first refresh token's expiry, it would otherwise run out
  // after one refresh token's lifetime while rotation keeps the session alive, and the navbar would offer "Sign up" to a signed-in visitor.
  return withAuthHint(request, response, next.expiresAt ?? expiresAt, true);
}

function withAuthHint(request: NextRequest, response: NextResponse, expiresAt: number, renew = false): NextResponse {
  if (renew || !request.cookies.has(AUTH_HINT_COOKIE)) {
    response.cookies.set(AUTH_HINT_COOKIE, '1', authHintCookieOptions(expiresAt));
  }
  return response;
}

export const config = {
  matcher: ['/dashboard/:path*', '/callback/:path*'],
};
