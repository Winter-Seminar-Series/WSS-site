import { Radio } from 'lucide-react';
import type { Metadata } from 'next';

import { getStreams } from '@/api/stream.api';
import { StreamSchedule } from '@/app/dashboard/stream/_components/StreamSchedule';
import { withAuth } from '@/lib/auth-guard';
import { EmptyPanel } from '@/ui/Panel';

export const metadata: Metadata = { title: 'Stream' };

export default async function StreamPage() {
  const { streams, loadedAt } = await withAuth(getStreams, '/dashboard/stream');

  if (streams.length === 0) {
    return (
      <EmptyPanel Icon={Radio} title="No live sessions yet">
        The sessions you registered for appear here once they are scheduled. Each one can be joined shortly before it
        starts.
      </EmptyPanel>
    );
  }

  return <StreamSchedule streams={streams} loadedAt={loadedAt} />;
}
