'use client';

import { useState } from 'react';

import { RewardCurve } from '@/components/referral/RewardCurve';
import { ambassadorRate, ambassadorRewardMultiple, nextAmbassadorRate, referralCountLabel } from '@/lib/referral';

/** The reward curve as a calculator: tapping a bar shows the rate and total reward for that many referrals. */
export function HeroReward() {
  const [count, setCount] = useState(5);
  const rate = ambassadorRate(count);
  const next = nextAmbassadorRate(count);
  const countLabel = referralCountLabel(count);

  return (
    <figure className="rounded-3xl bg-surface p-5 text-ink shadow-[0_24px_60px_-24px] shadow-black/50 sm:p-6">
      <figcaption className="flex items-baseline justify-between gap-3">
        <span className="text-sm font-bold tracking-[0.16em] text-brand-strong uppercase">Your reward</span>
        <span className="text-sm text-muted">Tap a bar to try it</span>
      </figcaption>
      <output aria-live="polite" className="mt-2 block">
        <span className="flex items-baseline gap-3">
          <span className="text-5xl font-extrabold tracking-[-0.04em]">{rate}%</span>
          <span className="text-sm leading-snug text-muted">
            of the full fee on each of
            <br />
            your {countLabel} {count === 1 ? 'referral' : 'referrals'}
          </span>
        </span>
        <span className="mt-3 block rounded-xl bg-brand-soft px-3 py-2 text-sm text-ink">
          Total: <strong>{ambassadorRewardMultiple(count)}× the full fee</strong>
          {next === undefined && ' or more'}
          {next !== undefined && <span className="text-muted"> · one more friend lifts you to {next}%</span>}
        </span>
      </output>
      <div className="mt-2">
        <RewardCurve selected={count} onSelect={setCount} compact />
      </div>
    </figure>
  );
}
