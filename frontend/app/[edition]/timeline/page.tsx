import type { Metadata } from 'next';
import Link from 'next/link';

import { getEditionSessions } from '@/api/events.api';
import { TimelineDay } from '@/app/[edition]/timeline/_components/TimelineDay';
import { RegisterCta } from '@/components/countdown/RegisterCta';
import { EmptyState } from '@/components/events/EventCard';
import { PageBody, PageHero } from '@/components/layout/PageHero';
import { JsonLd } from '@/components/seo/JsonLd';
import { formatEventDate } from '@/lib/dates';
import { editionStaticParams, resolveEdition } from '@/lib/edition-route';
import { editionPageMetadata } from '@/lib/metadata';
import { editionBreadcrumbs, editionScheduleJsonLd } from '@/lib/structured-data';
import { buildTimeline, dayNumber } from '@/lib/timeline';

// Temporarily dynamic while the data cache is off (PUBLIC_DATA_CACHE in services/http.ts); was `revalidate = 900`.
export const dynamic = 'force-dynamic';

export const generateStaticParams = editionStaticParams();

export async function generateMetadata({ params }: PageProps<'/[edition]/timeline'>): Promise<Metadata> {
  const edition = await resolveEdition(params, 'timeline');
  return editionPageMetadata(
    edition,
    'Timeline',
    `The full schedule of the ${edition.title}, ${edition.dateRange}: every talk, round table and break, hour by hour.`,
    '/timeline',
  );
}

export default async function TimelinePage({ params }: PageProps<'/[edition]/timeline'>) {
  const edition = await resolveEdition(params, 'timeline');
  const sessions = await getEditionSessions(edition);
  const days = buildTimeline(sessions, edition.agenda ?? [], edition.streamsInPerson).map((day) => ({
    ...day,
    number: dayNumber(edition.startDate, day.date),
  }));

  return (
    <>
      <JsonLd
        data={[
          editionScheduleJsonLd(edition, sessions),
          editionBreadcrumbs(edition, { title: 'Timeline', path: '/timeline' }),
        ]}
      />
      <PageHero
        image={edition.heroImage}
        context={edition.dateRange}
        title="Timeline"
        lead="Every talk, round table and break, hour by hour. Times are in Tehran time."
      >
        {days.length > 1 && (
          <nav aria-label="Days">
            <ul className="flex flex-wrap gap-2">
              {days.map((day) => (
                <li key={day.date}>
                  <Link
                    href={`#day-${day.number}-section`}
                    className="inline-flex min-h-11 items-center gap-2 rounded-full bg-white/12 px-4 text-sm font-semibold ring-1 ring-white/25 backdrop-blur-md transition-colors hover:bg-white hover:text-ink"
                  >
                    Day {day.number}
                    <span className="font-medium opacity-75">{formatEventDate(day.date)}</span>
                  </Link>
                </li>
              ))}
            </ul>
          </nav>
        )}
      </PageHero>
      <PageBody className="flex flex-col gap-16 md:gap-24">
        {days.length === 0 ? (
          <EmptyState>The schedule for this edition will be announced soon.</EmptyState>
        ) : (
          days.map((day) => <TimelineDay key={day.date} day={day} number={day.number} edition={edition} />)
        )}
      </PageBody>
      <RegisterCta edition={edition} />
    </>
  );
}
