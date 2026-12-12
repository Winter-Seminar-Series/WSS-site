'use client';

import { X } from 'lucide-react';
import { useRouter } from 'next/navigation';
import { useState } from 'react';

import { formatToman } from '@/lib/digits';
import type { ModeChange, ModeChangeOutcome } from '@/types/mode-change.type';
import { Alert } from '@/ui/Alert';

interface Props {
  outcome: ModeChangeOutcome;
  /** The participant's latest change, for the amounts. */
  latest: ModeChange | null;
  /** The mode they attend now. */
  modeName: string | null;
  needsNationalCode: boolean;
}

function message({ outcome, latest, modeName, needsNationalCode }: Props): {
  tone: 'success' | 'warning' | 'error';
  title: string;
  body: string;
} {
  const now = modeName ? `You now attend ${modeName.toLowerCase()}.` : 'Your registration has been changed.';
  switch (outcome) {
    case 'upgraded':
      return {
        tone: 'success',
        title: now,
        body: needsNationalCode
          ? 'Add your national code below: it is how you are checked in at the entrance.'
          : 'Your workshops and add-ons are unchanged.',
      };
    case 'downgraded': {
      if (!latest || latest.refundAmount <= 0) return { tone: 'success', title: now, body: 'No refund was due.' };
      const card = latest.refundCardLast4 ? ` to the card ending ${latest.refundCardLast4}` : '';
      return {
        tone: 'success',
        title: now,
        body: `The organisers will transfer ${formatToman(latest.refundAmount)}${card}. You can follow it under “Your changes”.`,
      };
    }
    case 'pending':
      return {
        tone: 'warning',
        title: 'We are waiting for the bank to confirm your payment.',
        body: 'Refresh this page in a minute. If you were charged and nothing changes within an hour, contact us.',
      };
    case 'failed':
      return {
        tone: 'error',
        title: 'The payment did not go through, so your registration is unchanged.',
        body: 'If money was taken from your account, your bank returns it within 72 hours. You can try again below.',
      };
  }
}

/** Says once how the change the participant just made went; dismissing it drops the `?modeChange=` from the URL. */
export function ModeChangeNotice(props: Props) {
  const router = useRouter();
  const [dismissed, setDismissed] = useState(false);
  if (dismissed) return null;
  const { tone, title, body } = message(props);

  return (
    <Alert tone={tone} className="relative pe-14">
      <p className="font-bold">{title}</p>
      <p className="mt-0.5 font-normal">{body}</p>
      <button
        type="button"
        aria-label="Dismiss"
        onClick={() => {
          setDismissed(true);
          router.replace('/dashboard/register', { scroll: false });
        }}
        className="absolute end-1.5 top-1.5 flex size-11 items-center justify-center rounded-full opacity-70 transition-opacity hover:opacity-100"
      >
        <X className="size-5" aria-hidden />
      </button>
    </Alert>
  );
}
