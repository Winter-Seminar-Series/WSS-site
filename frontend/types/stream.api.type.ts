import type { StreamKind } from '@/types/participant.type';

export interface StreamResponse {
  id: number;
  title: string;
  description: string;
  kind: StreamKind;
  speakers: string[];
  starts_at: string;
  ends_at: string;
  opens_at: string;
  closes_at: string;
}

export interface StreamLinkResponse {
  id: number;
  link: string;
}
