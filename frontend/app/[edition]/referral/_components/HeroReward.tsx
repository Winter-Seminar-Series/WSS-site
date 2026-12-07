'use client';

import { useState } from 'react';

import { RewardCurve } from '@/components/referral/RewardCurve';
import { ambassadorRate, referralCountLabel } from '@/lib/referral';

/** The reward curve as a calculator: tapping a bar shows the rate for that many referrals. */
export function HeroReward() {
  const [count, setCount] = useState(5);
  const rate = ambassadorRate(count);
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
      </output>
      <div className="mt-2">
        <RewardCurve selected={count} onSelect={setCount} compact />
      </div>
    </figure>
  );
}
