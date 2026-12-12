import { revalidatePath } from 'next/cache';
import { NextResponse } from 'next/server';
import type { NextRequest } from 'next/server';

import { verifyModeChange } from '@/api/mode-change.api';
import { parseId } from '@/lib/metadata';
import { outcomeOf, outcomePath } from '@/lib/mode-change';
import { SITE_URL } from '@/lib/site';
import { isHttpError } from '@/services/http';
import type { ModeChangeOutcome } from '@/types/mode-change.type';

/** The bank sends the participant back here after paying for an upgrade; confirm it, then show the registration. */
export async function GET(request: NextRequest, { params }: RouteContext<'/callback/mode-change/[id]'>) {
  const changeId = parseId((await params).id);
  if (!changeId) return NextResponse.redirect(new URL('/dashboard/register', SITE_URL));

  let outcome: ModeChangeOutcome;
  try {
    const change = await verifyModeChange(changeId);
    outcome =
      change.status === 'completed' ? outcomeOf(change.kind) : change.status === 'review' ? 'pending' : 'failed';
  } catch (error) {
    if (isHttpError(error, 401)) {
      return NextResponse.redirect(new URL(`/login?next=${encodeURIComponent(request.nextUrl.pathname)}`, SITE_URL));
    }
    // The bank has not answered yet (409 payment_pending), or the API is down: the participant may well have paid.
    outcome = isHttpError(error, 404) ? 'failed' : 'pending';
  }

  revalidatePath('/dashboard', 'layout');
  return NextResponse.redirect(new URL(outcomePath(outcome), SITE_URL));
}
