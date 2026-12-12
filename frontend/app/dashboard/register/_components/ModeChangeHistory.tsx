import { ArrowRight } from 'lucide-react';

import { formatDateTime } from '@/lib/dates';
import { formatToman } from '@/lib/digits';
import type { ModeChange } from '@/types/mode-change.type';

interface Props {
  changes: ModeChange[];
  /** Plan id → name. */
  planNames: Map<number, string>;
}

type Tone = 'success' | 'warning' | 'danger' | 'muted';

const TONE_CLASSES: Record<Tone, string> = {
  success: 'bg-success-soft text-success',
  warning: 'bg-warning-soft text-warning',
  danger: 'bg-danger-soft text-danger',
  muted: 'bg-canvas text-muted',
};

/** What the participant needs to know about one change, above all whether money is still on its way to them. */
function describe(change: ModeChange): { badge: string; tone: Tone; detail: string } {
  if (change.status === 'pending') {
    return { badge: 'Waiting for the bank', tone: 'warning', detail: 'Your registration changes once it confirms.' };
  }
  if (change.status === 'failed') {
    return { badge: 'Payment failed', tone: 'danger', detail: 'Nothing changed and nothing was charged.' };
  }
  if (change.status === 'review') {
    return {
      badge: 'With the organisers',
      tone: 'warning',
      detail: 'Your payment arrived; the organisers are settling this change and will contact you.',
    };
  }
  if (change.refundAmount > 0) {
    const card = change.refundCardLast4 ? ` to the card ending ${change.refundCardLast4}` : '';
    return change.refundedAt
      ? {
          badge: 'Refunded',
          tone: 'success',
          detail: `${formatToman(change.refundAmount)} sent${card} on ${formatDateTime(change.refundedAt)}.`,
        }
      : {
          badge: 'Refund on its way',
          tone: 'warning',
          detail: `The organisers will transfer ${formatToman(change.refundAmount)}${card}.`,
        };
  }
  return {
    badge: 'Done',
    tone: 'success',
    detail: change.amountDue > 0 ? `You paid ${formatToman(change.amountDue)}.` : 'No payment was needed.',
  };
}

/** Every change of mode in this edition, newest first. Failed attempts older than the latest change are left out. */
export function ModeChangeHistory({ changes, planNames }: Props) {
  const shown = changes.filter((change, index) => index === 0 || change.status !== 'failed');
  if (shown.length === 0) return null;

  return (
    <section aria-labelledby="mode-change-history-title" className="mt-6 border-t border-line-soft pt-6">
      <h3 id="mode-change-history-title" className="text-lg font-bold text-ink">
        Your changes
      </h3>
      <ol className="mt-4 flex flex-col divide-y divide-line-soft">
        {shown.map((change) => {
          const { badge, tone, detail } = describe(change);
          return (
            <li
              key={change.id}
              className="flex flex-wrap items-start justify-between gap-x-4 gap-y-2 py-3.5 first:pt-0"
            >
              <div className="min-w-0">
                <p className="flex flex-wrap items-center gap-x-2 font-semibold text-ink">
                  {planNames.get(change.fromPlanId) ?? 'Previous mode'}
                  <ArrowRight className="size-4 text-muted" aria-label="to" />
                  {planNames.get(change.toPlanId) ?? 'New mode'}
                </p>
                <p className="mt-0.5 text-sm text-muted">
                  <time dateTime={change.createdAt}>{formatDateTime(change.createdAt)}</time> · {detail}
                </p>
              </div>
              <span className={`shrink-0 rounded-full px-2.5 py-1 text-xs font-bold ${TONE_CLASSES[tone]}`}>
                {badge}
              </span>
            </li>
          );
        })}
      </ol>
    </section>
  );
}
