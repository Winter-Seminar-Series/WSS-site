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

/** Within this long of opening, a countdown says more than the clock time. */
export const COUNTDOWN_WINDOW_MS = 60 * 60 * 1000;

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
