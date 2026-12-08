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

/** Milliseconds until the phase next changes, or null once it has ended. */
export function msUntilNextPhase(stream: StreamWindow, now: number): number | null {
  const next = [stream.opensAt, stream.startsAt, stream.closesAt]
    .map((iso) => Date.parse(iso))
    .find((boundary) => boundary > now);
  // `closesAt` is inclusive, so the stream ends just after it.
  return next === undefined ? null : next - now + (next === Date.parse(stream.closesAt) ? 1 : 0);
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
