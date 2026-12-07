import Link from 'next/link';

import { CopyButton } from '@/components/dashboard/CopyButton';
import { RewardCurve } from '@/components/referral/RewardCurve';
import { ambassadorRate, ambassadorRewardMultiple, nextAmbassadorRate, referralLink } from '@/lib/referral';
import type { Referral } from '@/types/participant.type';
import { Panel } from '@/ui/Panel';

interface Props {
  referral: Referral;
  editionLabel: string;
}

function countLabel(count: number, editionLabel: string): string {
  if (count === 0) return `No one has registered with your code for the ${editionLabel} yet.`;
  return `${count} ${count === 1 ? 'person has' : 'people have'} registered with your code for the ${editionLabel}.`;
}

export function ReferralPanel({ referral, editionLabel }: Props) {
  const link = referralLink(referral.code);
  const count = referral.referredCount;
  const rate = ambassadorRate(count);
  const next = nextAmbassadorRate(count);
  const multiple = ambassadorRewardMultiple(count);

  return (
    <div className="flex flex-col gap-5 md:gap-6">
      <Panel
        id="referral-code"
        title="Your code"
        description="Share your code or link. Friends enter it when they register; it does not change their price."
      >
        <div className="flex flex-wrap items-center gap-3">
          <p className="rounded-xl bg-brand-soft px-4 py-2 font-mono text-2xl font-extrabold tracking-[0.2em] text-ink">
            {referral.code}
          </p>
          <CopyButton value={referral.code} label="Copy code" />
          <CopyButton value={link} label="Copy link" />
        </div>
      </Panel>

      <Panel
        id="referral-count"
        title="Your ambassador status"
        description={countLabel(count, editionLabel)}
        action={
          <Link
            href="/ambassadors"
            className="inline-flex min-h-11 shrink-0 items-center text-sm font-semibold text-brand-strong underline underline-offset-4"
          >
            How rewards work
          </Link>
        }
      >
        <dl className="grid gap-px overflow-hidden rounded-2xl bg-line-soft ring-1 ring-line-soft sm:grid-cols-3">
          <div className="flex flex-col-reverse justify-end gap-1 bg-surface p-4 md:p-5">
            <dt className="text-sm font-medium text-muted">Successful referrals</dt>
            <dd className="text-3xl font-extrabold tracking-[-0.04em] text-ink md:text-4xl">{count}</dd>
          </div>
          <div className="flex flex-col-reverse justify-end gap-1 bg-surface p-4 md:p-5">
            <dt className="text-sm font-medium text-muted">Your reward rate</dt>
            <dd className="text-3xl font-extrabold tracking-[-0.04em] text-brand-strong md:text-4xl">{rate}%</dd>
          </div>
          <div className="flex flex-col-reverse justify-end gap-1 bg-surface p-4 md:p-5">
            <dt className="text-sm font-medium text-muted">Your reward so far</dt>
            <dd className="text-3xl font-extrabold tracking-[-0.04em] text-ink md:text-4xl">
              {multiple}×<span className="ms-1.5 text-base font-semibold tracking-normal text-muted">the full fee</span>
            </dd>
          </div>
        </dl>

        <p className="mt-4 rounded-2xl bg-brand-soft px-4 py-3 text-[0.9375rem] font-semibold text-ink">
          {next === undefined
            ? `You are at the top rate: every referral earns you ${rate}% of the full registration fee.`
            : count === 0
              ? `Invite your first friend to start at ${next}% of the full registration fee.`
              : `One more friend lifts you to ${next}%, on all ${count + 1} of your referrals.`}
        </p>

        <div className="mt-4">
          <RewardCurve selected={count} tag="You" />
        </div>
        <p className="mt-4 text-sm text-muted">
          Rewards are calculated on the full original registration fee, before any discount.
        </p>
      </Panel>
    </div>
  );
}
