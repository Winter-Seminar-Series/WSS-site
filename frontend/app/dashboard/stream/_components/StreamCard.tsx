'use client';

import { CalendarClock, CheckCircle2, DoorOpen, Lock } from 'lucide-react';
import { type ReactNode, useEffect, useState } from 'react';

import { AttendButton } from '@/app/dashboard/stream/_components/AttendButton';
import { formatTimeOfDay } from '@/lib/dates';
import { msUntilNextPhase, streamPhase } from '@/lib/streams';
import type { StreamPhase } from '@/types/participant.type';
import { Button } from '@/ui/Button';
import { Disclosure } from '@/ui/Disclosure';

interface Props {
  streamId: number;
  opensAt: string;
  startsAt: string;
  closesAt: string;
  /** The phase the server saw, so the first render matches the HTML. */
  initialPhase: StreamPhase;
  heading: ReactNode;
  children: ReactNode;
}

// Browsers run a longer setTimeout at once; re-checking hourly keeps far-off streams safe.
const MAX_WAIT_MS = 60 * 60 * 1000;

/** Follows the wall clock so a stream becomes joinable, and later ends, without a reload. */
function useStreamPhase(opensAt: string, startsAt: string, closesAt: string, initial: StreamPhase): StreamPhase {
  const [phase, setPhase] = useState(initial);

  useEffect(() => {
    const stream = { opensAt, startsAt, closesAt };
    let timer: number | undefined;
    const update = () => {
      window.clearTimeout(timer);
      const now = Date.now();
      setPhase(streamPhase(stream, now));
      const wait = msUntilNextPhase(stream, now);
      if (wait !== null) timer = window.setTimeout(update, Math.min(wait, MAX_WAIT_MS));
    };
    // Timers stall while a laptop sleeps or a tab is in the background: catch up when it is visible again.
    const onVisible = () => {
      if (document.visibilityState === 'visible') update();
    };
    update();
    document.addEventListener('visibilitychange', onVisible);
    return () => {
      window.clearTimeout(timer);
      document.removeEventListener('visibilitychange', onVisible);
    };
  }, [opensAt, startsAt, closesAt]);

  return phase;
}

function PhaseBadge({ phase, opensAt }: { phase: StreamPhase; opensAt: string }) {
  switch (phase) {
    case 'live':
      return (
        <span className="flex items-center gap-2 text-sm font-bold text-danger">
          <span className="size-2 rounded-full bg-danger motion-safe:animate-live" aria-hidden />
          Live now
        </span>
      );
    case 'open':
      return (
        <span className="flex items-center gap-2 text-sm font-semibold text-success">
          <DoorOpen className="size-4" aria-hidden />
          Room open
        </span>
      );
    case 'upcoming':
      return (
        <span className="flex items-center gap-2 text-sm font-semibold text-muted">
          <CalendarClock className="size-4" aria-hidden />
          <span>
            Opens at <time dateTime={opensAt}>{formatTimeOfDay(opensAt)}</time>
          </span>
        </span>
      );
    case 'ended':
      return (
        <span className="flex items-center gap-2 text-sm font-semibold text-muted">
          <CheckCircle2 className="size-4" aria-hidden />
          Ended
        </span>
      );
  }
}

export function StreamCard({ streamId, opensAt, startsAt, closesAt, initialPhase, heading, children }: Props) {
  const phase = useStreamPhase(opensAt, startsAt, closesAt, initialPhase);

  return (
    <li
      className={`flex flex-col gap-3 rounded-3xl bg-surface p-2 ring-1 ring-line-soft sm:flex-row sm:items-start ${phase === 'ended' ? 'opacity-70' : ''}`}
    >
      <Disclosure
        className="grow border-transparent open:border-transparent open:shadow-none"
        summary={
          <div className="flex flex-col gap-1.5">
            <PhaseBadge phase={phase} opensAt={opensAt} />
            {heading}
          </div>
        }
      >
        {children}
      </Disclosure>
      {phase !== 'ended' && (
        <div className="px-2 pb-2 sm:p-3">
          {phase === 'upcoming' ? (
            <Button disabled variant="soft" className="w-full sm:w-auto sm:min-w-28">
              <Lock className="size-5" aria-hidden />
              Join
            </Button>
          ) : (
            <AttendButton eventId={streamId} live={phase === 'live'} />
          )}
        </div>
      )}
    </li>
  );
}
