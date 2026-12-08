import { Radio } from 'lucide-react';
import type { Metadata } from 'next';

import { getStreams } from '@/api/stream.api';
import { StreamCard } from '@/app/dashboard/stream/_components/StreamCard';
import { withAuth } from '@/lib/auth-guard';
import { formatEventDate, formatTimeOfDay } from '@/lib/dates';
import { STREAM_KIND_LABELS, groupStreamsByDay } from '@/lib/streams';
import { EmptyPanel } from '@/ui/Panel';
import { RichText } from '@/ui/RichText';

export const metadata: Metadata = { title: 'Stream' };

export default async function StreamPage() {
  const streams = await withAuth(getStreams, '/dashboard/stream');

  if (streams.length === 0) {
    return (
      <EmptyPanel Icon={Radio} title="No live sessions yet">
        The sessions you registered for appear here once they are scheduled. Each one can be joined shortly before it
        starts.
      </EmptyPanel>
    );
  }

  return (
    <div className="flex flex-col gap-10">
      {groupStreamsByDay(streams).map((day) => (
        <section key={day.date} aria-labelledby={`stream-day-${day.date}`} className="flex flex-col gap-4">
          <h2 id={`stream-day-${day.date}`} className="text-xl font-bold text-ink">
            <time dateTime={day.date}>{formatEventDate(day.date)}</time>
          </h2>
          <ul className="flex flex-col gap-3">
            {day.streams.map((stream) => (
              <StreamCard
                key={stream.id}
                streamId={stream.id}
                opensAt={stream.opensAt}
                startsAt={stream.startsAt}
                closesAt={stream.closesAt}
                initialPhase={stream.phase}
                heading={
                  <>
                    <span className="line-clamp-2 font-bold text-ink">{stream.title}</span>
                    <span className="text-sm text-muted">
                      <time dateTime={stream.startsAt}>{formatTimeOfDay(stream.startsAt)}</time>–
                      <time dateTime={stream.endsAt}>{formatTimeOfDay(stream.endsAt)}</time>
                      {' · '}
                      {STREAM_KIND_LABELS[stream.kind]}
                      {stream.speakers.length > 0 && ` · ${stream.speakers.join(', ')}`}
                    </span>
                  </>
                }
              >
                <RichText html={stream.descriptionHtml} className="text-ink/80" />
              </StreamCard>
            ))}
          </ul>
        </section>
      ))}
    </div>
  );
}
