import { toOrganization } from '@/api/events.api';
import { blurDataUrl } from '@/lib/blurhash';
import { CURRENT_EDITION } from '@/lib/editions';
import { markdownToHtml } from '@/lib/markdown';
import { splitDesignation, withCurrentOrganization } from '@/lib/speakers';
import { httpGet } from '@/services/http';
import type { StreamSchedule, StreamSpeaker } from '@/types/participant.type';
import type { StreamLinkResponse, StreamResponse, StreamSpeakerResponse } from '@/types/stream.api.type';

function toStreamSpeaker(speaker: StreamSpeakerResponse): StreamSpeaker {
  return {
    key: String(speaker.id),
    name: speaker.name,
    ...withCurrentOrganization(splitDesignation(speaker.designation), speaker.current_organization?.name),
    image: speaker.image,
    imageBlur: blurDataUrl(speaker.image_blurhash),
    currentOrganization: speaker.current_organization ? toOrganization(speaker.current_organization) : null,
  };
}

function nameOnly(name: string): StreamSpeaker {
  return {
    key: name,
    name,
    role: '',
    organization: null,
    image: null,
    imageBlur: blurDataUrl(null),
    currentOrganization: null,
  };
}

/** Every stream of the current edition the participant registered for, open or not, in start order. */
export async function getStreams(): Promise<StreamSchedule> {
  const response = await httpGet<StreamResponse[]>(`/skyroom/${CURRENT_EDITION.eventId}/`, { auth: true });
  const streams = await Promise.all(
    response.map(async (stream) => ({
      id: stream.id,
      title: stream.title,
      descriptionHtml: await markdownToHtml(stream.description),
      kind: stream.kind,
      speakers: stream.speaker_profiles?.map(toStreamSpeaker) ?? stream.speakers.map(nameOnly),
      startsAt: stream.starts_at,
      endsAt: stream.ends_at,
      opensAt: stream.opens_at,
      closesAt: stream.closes_at,
    })),
  );
  return { streams, loadedAt: Date.now() };
}

export async function getStreamLink(streamId: number): Promise<string> {
  const { link } = await httpGet<StreamLinkResponse>(`/skyroom/link/${streamId}/`, { auth: true });
  return link;
}
