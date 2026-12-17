import type { CareerStep } from '@/types/event.type';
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

/** Who presents a stream. Without a profile from the API (older backends) only the name is known. */
export interface StreamSpeaker {
  /** The speaker id, or the name when there is no profile. */
  key: string;
  name: string;
  role: string;
  organization: string | null;
  image: string | null;
  imageBlur: string;
  currentOrganization: CareerStep | null;
}

export interface Stream {
  id: number;
  title: string;
  descriptionHtml: string;
  kind: StreamKind;
  speakers: StreamSpeaker[];
  /** ISO timestamps. The room can be joined from `opensAt` until `closesAt`. */
  startsAt: string;
  endsAt: string;
  opensAt: string;
  closesAt: string;
}

export interface StreamSchedule {
  streams: Stream[];
  /** Epoch ms when the list was loaded: the clock the first render uses, so server and client HTML match. */
  loadedAt: number;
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

export interface AcceptedPoster {
  id: number;
  /** Empty when the poster has no title yet. */
  title: string;
  authorName: string;
  /** Signed URL; it expires, so the dashboard opens it through `/dashboard/poster/file/[id]`. */
  url: string;
}

/** Whether voting is open now, from the edition's window. `none` means the organisers have not set one. */
export type PosterVotingStatus = 'none' | 'upcoming' | 'open' | 'closed';

export interface PosterBallot {
  /** Ids of the posters the participant voted for. */
  posters: number[];
  canVote: boolean;
  maxVotes: number;
  status: PosterVotingStatus;
  opensAt: string | null;
  closesAt: string | null;
}

export interface PosterSubmission {
  /** Signed URL; it expires, so the dashboard page fetches it fresh. */
  url: string;
  title: string;
}

export interface Cv {
  fileName: string;
  /** Bytes. */
  size: number;
  /** ISO timestamp of the last upload. */
  updatedAt: string;
}

export type ActionResult<T = undefined> = { ok: true; data: T } | { ok: false; error: string };

/** The ID card of a participant registered in person. */
export interface IdCard {
  /** As printed on the badge, e.g. `p20264844`. */
  participantId: string;
  /** Empty when the participant registered without a name. */
  name: string;
}

export interface Referral {
  code: string;
  /** People who registered for the edition with this code. */
  referredCount: number;
}
