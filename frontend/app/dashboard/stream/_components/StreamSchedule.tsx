'use client';

import { useEffect, useState } from 'react';

import { OnAirPanel } from '@/app/dashboard/stream/_components/OnAirPanel';
import { StreamRow } from '@/app/dashboard/stream/_components/StreamRow';
import { formatEventDate, tehranDate } from '@/lib/dates';
import { groupStreamsByDay, nextPhaseChange, spotlight, streamPhase } from '@/lib/streams';
import type { Stream } from '@/types/participant.type';

interface Props {
  streams: Stream[];
  /** Server time of the load: the first render uses it so its HTML matches the server's. */
  loadedAt: number;
}

// Countdowns show minutes, so a refresh this often keeps them right; phase changes get their own exact timer.
const TICK_MS = 15_000;

/** Follows the wall clock, so rooms unlock and end without a reload. */
function useNow(streams: Stream[], loadedAt: number): number {
  const [now, setNow] = useState(loadedAt);

  useEffect(() => {
    let timer: number | undefined;
    const tick = () => {
      window.clearTimeout(timer);
      const current = Date.now();
      setNow(current);
      const change = nextPhaseChange(streams, current);
      if (change !== null) timer = window.setTimeout(tick, Math.min(change - current, TICK_MS));
    };
    // Timers stall while a laptop sleeps or the tab is hidden: catch up as soon as it is visible again.
    const onVisible = () => {
      if (document.visibilityState === 'visible') tick();
    };
    tick();
    document.addEventListener('visibilitychange', onVisible);
    return () => {
      window.clearTimeout(timer);
      document.removeEventListener('visibilitychange', onVisible);
    };
  }, [streams]);

  return now;
}

export function StreamSchedule({ streams, loadedAt }: Props) {
  const now = useNow(streams, loadedAt);
  const today = tehranDate(new Date(now).toISOString());

  return (
    <div className="flex flex-col gap-10">
      <OnAirPanel spotlight={spotlight(streams, now)} now={now} />

      {groupStreamsByDay(streams).map((day) => (
        <section key={day.date} aria-labelledby={`stream-day-${day.date}`} className="flex flex-col gap-5">
          <h2 id={`stream-day-${day.date}`} className="flex items-center gap-3 text-xl font-bold text-ink">
            <time dateTime={day.date}>{formatEventDate(day.date)}</time>
            {day.date === today && (
              <span className="rounded-full bg-brand-soft px-2.5 py-0.5 text-sm font-semibold text-brand-strong">
                Today
              </span>
            )}
          </h2>
          <ol>
            {day.streams.map((stream) => (
              <StreamRow key={stream.id} stream={stream} phase={streamPhase(stream, now)} now={now} />
            ))}
          </ol>
        </section>
      ))}
    </div>
  );
}
