import { CalendarClock, CircleCheck, DoorOpen } from 'lucide-react';

import { AttendButton } from '@/app/dashboard/stream/_components/AttendButton';
import { StreamFaces, StreamSpeakerNames } from '@/app/dashboard/stream/_components/StreamSpeakers';
import { formatEventDate, formatTimeOfDay, tehranDate } from '@/lib/dates';
import { STREAM_KIND_LABELS, type Spotlight, formatTimeUntil, streamPhase } from '@/lib/streams';
import type { Stream } from '@/types/participant.type';

interface Props {
  spotlight: Spotlight;
  now: number;
}

function heading(spotlight: Spotlight, now: number): string {
  if (spotlight.kind === 'done') return 'All your sessions have ended';
  if (spotlight.kind === 'next') {
    const [first] = spotlight.streams;
    const wait = first ? formatTimeUntil(Date.parse(first.opensAt) - now) : '';
    return `Next room opens in ${wait}`;
  }
  const live = spotlight.streams.filter((stream) => streamPhase(stream, now) === 'live').length;
  if (live === 0) return spotlight.streams.length === 1 ? 'Your next session is about to start' : 'Rooms are open';
  return live === 1 ? 'On air now' : `${live} sessions on air`;
}

function SpotlightItem({ stream, now }: { stream: Stream; now: number }) {
  const phase = streamPhase(stream, now);
  const today = tehranDate(new Date(now).toISOString()) === tehranDate(stream.startsAt);

  return (
    <li className="grid gap-5 py-6 first:pt-0 last:pb-0 sm:grid-cols-[auto_minmax(0,1fr)_auto] sm:items-center sm:gap-6">
      <StreamFaces speakers={stream.speakers} size={88} ringClassName="ring-ink-deep" />
      <div className="flex min-w-0 flex-col gap-2">
        <p className="text-sm text-white/65">
          {STREAM_KIND_LABELS[stream.kind]}
          {', '}
          {!today && <>{formatEventDate(tehranDate(stream.startsAt))}, </>}
          <time dateTime={stream.startsAt}>{formatTimeOfDay(stream.startsAt)}</time> to{' '}
          <time dateTime={stream.endsAt}>{formatTimeOfDay(stream.endsAt)}</time>
        </p>
        <h3 className="text-2xl leading-tight font-bold text-balance text-white sm:text-[1.75rem]">{stream.title}</h3>
        <StreamSpeakerNames speakers={stream.speakers} tone="dark" />
      </div>
      {phase === 'upcoming' ? (
        <p className="flex min-h-13 items-center justify-center gap-2 rounded-full border border-white/20 px-6 text-sm font-semibold whitespace-nowrap text-white/80">
          <CalendarClock className="size-4" aria-hidden />
          Opens at <time dateTime={stream.opensAt}>{formatTimeOfDay(stream.opensAt)}</time>
        </p>
      ) : (
        <AttendButton eventId={stream.id} live size="lg" className="w-full sm:w-auto sm:min-w-36" />
      )}
    </li>
  );
}

/** The one thing the page is for: what can be joined right now, or how long until the next room opens. */
export function OnAirPanel({ spotlight, now }: Props) {
  const live = spotlight.kind === 'now' && spotlight.streams.some((stream) => streamPhase(stream, now) === 'live');

  return (
    <section
      aria-labelledby="on-air-heading"
      className="relative overflow-hidden rounded-[2rem] bg-ink-deep p-6 text-white sm:p-8"
    >
      <h2 id="on-air-heading" className="mb-6 flex items-center gap-2.5 text-base font-bold text-white/90">
        {spotlight.kind === 'now' &&
          (live ? (
            <span className="size-2.5 rounded-full bg-danger motion-safe:animate-live" aria-hidden />
          ) : (
            <DoorOpen className="size-5 text-success-soft" aria-hidden />
          ))}
        {spotlight.kind === 'next' && <CalendarClock className="size-5 text-brand-muted" aria-hidden />}
        {spotlight.kind === 'done' && <CircleCheck className="size-5 text-brand-muted" aria-hidden />}
        <span>{heading(spotlight, now)}</span>
      </h2>

      {spotlight.kind === 'done' ? (
        <p className="max-w-prose text-white/70">
          Thanks for joining. Each session you registered for is listed below.
        </p>
      ) : (
        <ul className="divide-y divide-white/10">
          {spotlight.streams.map((stream) => (
            <SpotlightItem key={stream.id} stream={stream} now={now} />
          ))}
        </ul>
      )}
    </section>
  );
}
