import type { Metadata } from 'next';

import { Hero } from '@/app/[edition]/_components/Hero';
import { Highlights } from '@/app/[edition]/_components/Highlights';
import { SpeakersSection } from '@/app/[edition]/_components/SpeakersSection';
import { StaffSection } from '@/app/[edition]/_components/StaffSection';
import { RegisterCta } from '@/components/countdown/RegisterCta';
import { Programs } from '@/components/landing/Programs';
import { JsonLd } from '@/components/seo/JsonLd';
import { editionStaticParams, resolveEdition } from '@/lib/edition-route';
import { editionHref, isCurrentEdition, isUpcoming } from '@/lib/editions';
import { pageMetadata, summarize } from '@/lib/metadata';
import { SITE_DESCRIPTION } from '@/lib/site';
import { editionJsonLd } from '@/lib/structured-data';

// Temporarily dynamic while the data cache is off (PUBLIC_DATA_CACHE in services/http.ts); was `revalidate = 900`.
export const dynamic = 'force-dynamic';

export const generateStaticParams = editionStaticParams();

export async function generateMetadata({ params }: PageProps<'/[edition]'>): Promise<Metadata> {
  const edition = await resolveEdition(params);
  // The current edition's home is the site's home: it keeps the root layout's title and description.
  // The Persian summary (app/fa) is the Persian alternate of the current edition's home.
  if (isCurrentEdition(edition)) {
    return { alternates: { canonical: '/', languages: { en: '/', fa: '/fa', 'x-default': '/' } } };
  }
  return pageMetadata(
    edition.title,
    summarize(`${edition.title}, ${edition.dateRange}. ${SITE_DESCRIPTION}`, SITE_DESCRIPTION),
    editionHref(edition),
    { edition, fullTitle: `${edition.title} (${edition.label}) — Sharif University of Technology` },
  );
}

export default async function HomePage({ params }: PageProps<'/[edition]'>) {
  const edition = await resolveEdition(params);

  return (
    <>
      <JsonLd data={editionJsonLd(edition)} />
      <Hero edition={edition} upcoming={isCurrentEdition(edition) && isUpcoming(edition)} />
      <Highlights edition={edition} />
      <Programs edition={edition} />
      <SpeakersSection edition={edition} />
      <StaffSection edition={edition} />
      <RegisterCta edition={edition} />
    </>
  );
}
