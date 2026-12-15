import type { Metadata } from 'next';
import { notFound } from 'next/navigation';

import { getLabBrochure } from '@/api/lab-lounge.api';
import { withAuth } from '@/lib/auth-guard';
import { REGISTRATION } from '@/lib/dashboard';
import { CURRENT_EDITION } from '@/lib/editions';

import { LabBrochureForm } from './_components/LabBrochureForm';

export const metadata: Metadata = { title: 'Lab Lounge' };

export default async function LabLoungeDashboardPage() {
  if (!REGISTRATION.labBrochureVisible) notFound();
  const brochure = await withAuth(() => getLabBrochure(CURRENT_EDITION.eventId), '/dashboard/lab-lounge');

  return <LabBrochureForm current={brochure} open={REGISTRATION.labBrochureSubmissionOpen} />;
}
