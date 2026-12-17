import { ChevronDown, CircleCheck, DoorOpen, Lock } from 'lucide-react';

import { AttendButton } from '@/app/dashboard/stream/_components/AttendButton';
import { StreamFaces, StreamSpeakerNames } from '@/app/dashboard/stream/_components/StreamSpeakers';
import { formatTimeOfDay } from '@/lib/dates';
import { COUNTDOWN_WINDOW_MS, STREAM_KIND_LABELS, formatTimeUntil } from '@/lib/streams';
import type { Stream, StreamPhase } from '@/types/participant.type';
import { RichText } from '@/ui/RichText';

interface Props {
  stream: Stream;
  phase: StreamPhase;
  now: number;
}

const DOT_CLASSES: Record<StreamPhase, string> = {
  live: 'bg-danger motion-safe:animate-live',
  open: 'bg-success',
  upcoming: 'bg-surface ring-2 ring-line ring-inset',
  ended: 'bg-muted/40',
};

function PhaseLabel({ phase }: { phase: StreamPhase }) {
  if (phase === 'live') {
    return (
      <span className="flex items-center gap-1.5 font-bold text-danger">
        <span className="size-2 rounded-full bg-danger motion-safe:animate-live" aria-hidden />
        Live now
      </span>
    );
  }
  if (phase === 'open') {
    return (
      <span className="flex items-center gap-1.5 font-semibold text-success">
        <DoorOpen className="size-4" aria-hidden />
        Room open
      </span>
    );
  }
  if (phase === 'ended') {
    return (
      <span className="flex items-center gap-1.5 font-semibold text-muted">
        <CircleCheck className="size-4" aria-hidden />
        Ended
      </span>
    );
  }
  return null;
}

function OpensAt({ opensAt, now }: { opensAt: string; now: number }) {
  const wait = Date.parse(opensAt) - now;
  return (
    <p className="flex min-h-11 items-center justify-center gap-2 rounded-full bg-canvas px-4 text-sm font-semibold whitespace-nowrap text-muted">
      <Lock className="size-4" aria-hidden />
      {wait < COUNTDOWN_WINDOW_MS ? (
        <span>Opens in {formatTimeUntil(wait)}</span>
      ) : (
        <span>
          Opens at <time dateTime={opensAt}>{formatTimeOfDay(opensAt)}</time>
        </span>
      )}
    </p>
  );
}

/**
 * One session on the day's rail. Columns are fixed, so opening the details never moves the header. Phones have no room
 * for the time column and the rail: the card takes the full width and shows the time in its first line.
 */
export function StreamRow({ stream, phase, now }: Props) {
  const ended = phase === 'ended';
  const panel = stream.speakers.length > 1;

  return (
    <li className="group/day sm:grid sm:grid-cols-[4.5rem_minmax(0,1fr)] sm:gap-x-4">
      <p className={`hidden pt-5 text-right leading-tight tabular-nums sm:block ${ended ? 'text-muted' : 'text-ink'}`}>
        <time dateTime={stream.startsAt} className="block text-sm font-bold">
          {formatTimeOfDay(stream.startsAt)}
        </time>
        <time dateTime={stream.endsAt} className="block text-xs text-muted">
          {formatTimeOfDay(stream.endsAt)}
        </time>
      </p>

      <div className="relative pb-4 group-last/day:pb-0 sm:pl-7">
        <span
          className="absolute top-0 bottom-0 left-[5px] w-px bg-line group-first/day:top-6 group-last/day:bottom-auto group-last/day:h-6 group-only/day:hidden max-sm:hidden"
          aria-hidden
        />
        <span
          className={`absolute top-6 left-0 size-[11px] rounded-full max-sm:hidden ${DOT_CLASSES[phase]}`}
          aria-hidden
        />

        <article
          className={`rounded-3xl bg-surface ring-1 transition-shadow ${phase === 'live' ? 'shadow-card ring-danger/30' : 'ring-line-soft'} ${ended ? 'opacity-75' : ''}`}
        >
          <div className="grid gap-4 p-4 sm:grid-cols-[minmax(0,1fr)_auto] sm:items-center sm:p-5">
            <div className={`flex min-w-0 gap-4 ${panel ? 'max-sm:flex-col max-sm:gap-3' : ''}`}>
              <StreamFaces speakers={stream.speakers} size={56} />
              <div className="flex min-w-0 flex-col gap-1.5">
                <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-sm">
                  <span className={`font-semibold tabular-nums sm:hidden ${ended ? 'text-muted' : 'text-ink'}`}>
                    <time dateTime={stream.startsAt}>{formatTimeOfDay(stream.startsAt)}</time>
                    {' – '}
                    <time dateTime={stream.endsAt}>{formatTimeOfDay(stream.endsAt)}</time>
                  </span>
                  <PhaseLabel phase={phase} />
                  <span className="text-muted">{STREAM_KIND_LABELS[stream.kind]}</span>
                </div>
                <h3 className="text-lg leading-snug font-bold text-balance text-ink">{stream.title}</h3>
                <StreamSpeakerNames speakers={stream.speakers} />
              </div>
            </div>

            {phase === 'upcoming' && <OpensAt opensAt={stream.opensAt} now={now} />}
            {(phase === 'open' || phase === 'live') && <AttendButton eventId={stream.id} live={phase === 'live'} />}
          </div>

          {stream.descriptionHtml && (
            <details className="group/details border-t border-line-soft">
              <summary className="flex min-h-11 cursor-pointer list-none items-center gap-2 rounded-b-3xl px-4 text-sm font-semibold text-brand-strong transition-colors group-open/details:rounded-none hover:bg-canvas sm:px-5 [&::-webkit-details-marker]:hidden">
                <ChevronDown
                  className="size-4 transition-transform duration-200 group-open/details:rotate-180"
                  aria-hidden
                />
                About this session
              </summary>
              <div className="px-4 pt-1 pb-5 sm:px-5">
                <RichText html={stream.descriptionHtml} className="text-ink/80" />
              </div>
            </details>
          )}
        </article>
      </div>
    </li>
  );
}
