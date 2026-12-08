import type { OrganizationResponse } from '@/types/events.api.type';
import type { StreamKind } from '@/types/participant.type';

export interface StreamSpeakerResponse {
  id: number;
  name: string;
  designation: string;
  image: string | null;
  image_blurhash: string;
  current_organization: OrganizationResponse | null;
}

export interface StreamResponse {
  id: number;
  title: string;
  description: string;
  kind: StreamKind;
  speakers: string[];
  /** Absent from backends older than this field: fall back to `speakers`. */
  speaker_profiles?: StreamSpeakerResponse[];
  starts_at: string;
  ends_at: string;
  opens_at: string;
  closes_at: string;
}

export interface StreamLinkResponse {
  id: number;
  link: string;
}
