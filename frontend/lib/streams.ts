import { tehranDate } from '@/lib/dates';
import type { Stream, StreamKind, StreamPhase } from '@/types/participant.type';

export const STREAM_KIND_LABELS: Record<StreamKind, string> = {
  seminar: 'Seminar',
  workshop: 'Workshop',
  round_table: 'Round table',
  lab_talk: 'Lab talk',
  poster_session: 'Poster session',
};

type StreamWindow = Pick<Stream, 'opensAt' | 'startsAt' | 'closesAt'>;

export function streamPhase(stream: StreamWindow, now: number): StreamPhase {
  if (now < Date.parse(stream.opensAt)) return 'upcoming';
  if (now < Date.parse(stream.startsAt)) return 'open';
  if (now <= Date.parse(stream.closesAt)) return 'live';
  return 'ended';
}

export function isJoinable(phase: StreamPhase): boolean {
  return phase === 'open' || phase === 'live';
}

/** The next moment any stream changes phase, or null once all have ended. `closesAt` is inclusive. */
export function nextPhaseChange(streams: StreamWindow[], now: number): number | null {
  let next: number | null = null;
  for (const stream of streams) {
    for (const boundary of [Date.parse(stream.opensAt), Date.parse(stream.startsAt), Date.parse(stream.closesAt) + 1]) {
      if (boundary > now && (next === null || boundary < next)) next = boundary;
    }
  }
  return next;
}

export type Spotlight = { kind: 'now'; streams: Stream[] } | { kind: 'next'; streams: Stream[] } | { kind: 'done' };

/** What the top of the page is about: every session that can be joined now, else the next one(s) to open. */
export function spotlight(streams: Stream[], now: number): Spotlight {
  const joinable = streams.filter((stream) => isJoinable(streamPhase(stream, now)));
  if (joinable.length > 0) return { kind: 'now', streams: joinable };

  const upcoming = streams.filter((stream) => streamPhase(stream, now) === 'upcoming');
  const first = Math.min(...upcoming.map((stream) => Date.parse(stream.opensAt)));
  const next = upcoming.filter((stream) => Date.parse(stream.opensAt) === first);
  return next.length > 0 ? { kind: 'next', streams: next } : { kind: 'done' };
}

/** `8_040_000` → `2 h 14 min`; whole days past 24 hours. */
export function formatTimeUntil(ms: number): string {
  const minutes = Math.ceil(ms / 60_000);
  if (minutes <= 1) return 'a minute';
  if (minutes < 60) return `${minutes} min`;
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return minutes % 60 === 0 ? `${hours} h` : `${hours} h ${minutes % 60} min`;
  const days = Math.floor(hours / 24);
  return days === 1 ? '1 day' : `${days} days`;
}

export interface StreamDay {
  /** `YYYY-MM-DD`, Tehran. */
  date: string;
  streams: Stream[];
}

/** Streams arrive in start order; days keep that order. */
export function groupStreamsByDay(streams: Stream[]): StreamDay[] {
  const days = new Map<string, Stream[]>();
  for (const stream of streams) {
    const date = tehranDate(stream.startsAt);
    days.set(date, [...(days.get(date) ?? []), stream]);
  }
  return [...days].map(([date, dayStreams]) => ({ date, streams: dayStreams }));
}
