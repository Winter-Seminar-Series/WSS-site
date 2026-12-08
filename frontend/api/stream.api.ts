import { CURRENT_EDITION } from '@/lib/editions';
import { markdownToHtml } from '@/lib/markdown';
import { streamPhase } from '@/lib/streams';
import { httpGet } from '@/services/http';
import type { Stream } from '@/types/participant.type';
import type { StreamLinkResponse, StreamResponse } from '@/types/stream.api.type';

/** Every stream of the current edition the participant registered for, open or not, in start order. */
export async function getStreams(): Promise<Stream[]> {
  const response = await httpGet<StreamResponse[]>(`/skyroom/${CURRENT_EDITION.eventId}/`, { auth: true });
  const now = Date.now();
  return Promise.all(
    response.map(async (stream) => {
      const window = { opensAt: stream.opens_at, startsAt: stream.starts_at, closesAt: stream.closes_at };
      return {
        id: stream.id,
        title: stream.title,
        descriptionHtml: await markdownToHtml(stream.description),
        kind: stream.kind,
        speakers: stream.speakers,
        endsAt: stream.ends_at,
        ...window,
        phase: streamPhase(window, now),
      };
    }),
  );
}

export async function getStreamLink(streamId: number): Promise<string> {
  const { link } = await httpGet<StreamLinkResponse>(`/skyroom/link/${streamId}/`, { auth: true });
  return link;
}
