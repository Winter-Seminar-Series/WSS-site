import { NextResponse } from 'next/server';

import { getAcceptedPosters } from '@/api/poster-session.api';
import { CURRENT_EDITION } from '@/lib/editions';
import { SITE_URL } from '@/lib/site';
import { isHttpError } from '@/services/http';

// Only send the visitor to our own bucket, whatever the API returns (as app/files/[id] does).
const TRUSTED_FILE_HOST = 's3.ir-thr-at1.arvanstorage.ir';

const notFound = () => NextResponse.json({ error: 'This poster is not available.' }, { status: 404 });

/**
 * Opens one of the edition's accepted posters. The API's signed URL expires, so it is fetched on every click instead
 * of being baked into the voting page, which may have been open for hours.
 */
export async function GET(_request: Request, { params }: RouteContext<'/dashboard/poster/file/[id]'>) {
  const id = Number((await params).id);
  if (!Number.isInteger(id) || id <= 0) return notFound();

  let posters: Awaited<ReturnType<typeof getAcceptedPosters>>;
  try {
    posters = await getAcceptedPosters(CURRENT_EDITION.eventId);
  } catch (error) {
    // Behind nginx the request URL carries the internal host; redirects use the public origin.
    if (isHttpError(error, 401)) return NextResponse.redirect(new URL('/login?next=%2Fdashboard%2Fposter', SITE_URL));
    return NextResponse.json({ error: 'The poster is not available right now.' }, { status: 502 });
  }

  let url: URL;
  try {
    url = new URL(posters?.find((poster) => poster.id === id)?.url ?? '');
  } catch {
    return notFound();
  }
  if (url.protocol !== 'https:' || url.hostname !== TRUSTED_FILE_HOST) return notFound();

  const response = NextResponse.redirect(url, 303);
  response.headers.set('Cache-Control', 'private, no-store');
  response.headers.set('X-Robots-Tag', 'noindex');
  return response;
}
