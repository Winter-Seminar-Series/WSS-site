import type { Gender, Grade } from '@/types/participant.api.type';

export interface Profile {
  email: string;
  firstName: string;
  lastName: string;
  nationalCode: string;
  phoneNumber: string;
  city: string;
  birthDate: string;
  gender: Gender;
  university: string;
  major: string;
  job: string;
  isOpenToWork: boolean;
  fieldsOfInterest: string;
  grade: Grade | '';
  introductionMethod: string;
  linkedin: string;
  github: string;
}

export interface Participation {
  planId: number;
  licenseKey: string | null;
}

export interface Certificate {
  id: number;
  plan: string;
  /** `core_event.id` of the edition the certificate belongs to. */
  eventId: number;
  /** ISO date. */
  date: string;
  fileId: string;
}

export type StreamKind = 'seminar' | 'workshop' | 'round_table' | 'lab_talk' | 'poster_session';

/** Where a stream is in its window: `open` is joinable before the start, `live` from the start until it closes. */
export type StreamPhase = 'upcoming' | 'open' | 'live' | 'ended';

export interface Stream {
  id: number;
  title: string;
  descriptionHtml: string;
  kind: StreamKind;
  speakers: string[];
  /** ISO timestamps. The room can be joined from `opensAt` until `closesAt`. */
  startsAt: string;
  endsAt: string;
  opensAt: string;
  closesAt: string;
  /** As of when the list was loaded; the page keeps it current. */
  phase: StreamPhase;
}

export interface VideoLicense {
  title: string;
  licenseKey: string;
}

/** Shared result type for Server Actions: expected failures are values, not throws. */
/** The participant's CV for one edition. Every edition has its own; none is carried over. */
export interface LabBrochure {
  labName: string;
  /** Signed URL; it expires, so the dashboard page fetches it fresh. */
  url: string;
}

export interface Cv {
  fileName: string;
  /** Bytes. */
  size: number;
  /** ISO timestamp of the last upload. */
  updatedAt: string;
}

export type ActionResult<T = undefined> = { ok: true; data: T } | { ok: false; error: string };

export interface Referral {
  code: string;
  /** People who registered for the edition with this code. */
  referredCount: number;
}
