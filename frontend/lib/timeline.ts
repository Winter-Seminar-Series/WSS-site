import type { AgendaItem } from '@/lib/editions';
import type { SubEvent } from '@/types/event.type';

export type Venue = 'in-person' | 'online' | 'hybrid';

/** One slot of the day: the sessions that start together (parallel tracks), or the fixed parts of the programme that do. */
export type TimelineEntry =
  | { kind: 'sessions'; start: string; end: string; venue: Venue; sessions: SubEvent[] }
  | { kind: 'moment'; start: string; end: string; venue: Venue; items: AgendaItem[] };

export interface TimelineDay {
  /** `YYYY-MM-DD`, Tehran. */
  date: string;
  entries: TimelineEntry[];
}

/** `9:00`, `09:00` and `09:00:00` all sort as `09:00`. */
function clock(time: string): string {
  return time.slice(0, 5).padStart(5, '0');
}

/** The day's place in the edition, counted from its first day, so a schedule with nothing on day 1 starts at day 2. */
export function dayNumber(startDate: string, date: string): number {
  const utc = (value: string) => Date.parse(`${value}T00:00:00Z`);
  return Math.round((utc(date) - utc(startDate)) / 86_400_000) + 1;
}

/**
 * The schedule of an edition, day by day: its sessions, grouped where they run in parallel, interleaved with the
 * registry's agenda. `streamsInPerson` labels in-person sessions as hybrid.
 */
export function buildTimeline(sessions: SubEvent[], agenda: AgendaItem[], streamsInPerson = false): TimelineDay[] {
  const slots = new Map<string, SubEvent[]>();
  for (const session of sessions) {
    const key = `${session.date} ${clock(session.startTime)}`;
    slots.set(key, [...(slots.get(key) ?? []), session]);
  }

  // Fixed parts that start together (the poster session and the Lab Lounge) share one row, like parallel sessions.
  const moments = new Map<string, AgendaItem[]>();
  for (const item of agenda) {
    const key = `${item.date} ${clock(item.start)}`;
    moments.set(key, [...(moments.get(key) ?? []), item]);
  }

  const entries: (TimelineEntry & { date: string })[] = [
    ...[...slots.values()].map((group) => {
      const [first] = group as [SubEvent, ...SubEvent[]];
      const venue: Venue = first.venue === 'online' ? 'online' : streamsInPerson ? 'hybrid' : 'in-person';
      const end =
        group
          .map((session) => clock(session.endTime))
          .sort()
          .at(-1) ?? clock(first.endTime);
      return {
        kind: 'sessions' as const,
        date: first.date,
        start: clock(first.startTime),
        end,
        venue,
        sessions: group,
      };
    }),
    ...[...moments.values()].map((group) => {
      const [first] = group as [AgendaItem, ...AgendaItem[]];
      return {
        kind: 'moment' as const,
        date: first.date,
        start: clock(first.start),
        end:
          group
            .map((item) => clock(item.end))
            .sort()
            .at(-1) ?? clock(first.end),
        venue: first.venue,
        items: group,
      };
    }),
  ];

  const days = new Map<string, TimelineEntry[]>();
  for (const { date, ...entry } of entries.sort((a, b) =>
    `${a.date} ${a.start}`.localeCompare(`${b.date} ${b.start}`),
  )) {
    days.set(date, [...(days.get(date) ?? []), entry]);
  }
  return [...days].map(([date, dayEntries]) => ({ date, entries: dayEntries }));
}
