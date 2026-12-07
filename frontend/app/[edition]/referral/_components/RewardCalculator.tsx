'use client';

import { Minus, Plus } from 'lucide-react';
import { useState } from 'react';

import { RewardCurve } from '@/components/referral/RewardCurve';
import {
  AMBASSADOR_RATES,
  ambassadorRate,
  ambassadorRewardMultiple,
  nextAmbassadorRate,
  referralCountLabel,
} from '@/lib/referral';

const LAST = AMBASSADOR_RATES.length;

export function RewardCalculator() {
  const [count, setCount] = useState(5);
  const rate = ambassadorRate(count);
  const next = nextAmbassadorRate(count);
  const countLabel = referralCountLabel(count);
  const multiple = ambassadorRewardMultiple(count);

  return (
    <div className="grid overflow-hidden rounded-3xl border border-line bg-surface shadow-[0_24px_60px_-32px] shadow-ink/25 lg:grid-cols-[3fr_2fr]">
      <figure className="p-5 sm:p-8">
        <figcaption className="flex flex-wrap items-baseline justify-between gap-2">
          <span className="font-extrabold text-ink">Reward rate per successful referral</span>
          <span className="text-sm text-muted">Tap a bar to try it</span>
        </figcaption>

        <div className="mt-2">
          <RewardCurve selected={count} onSelect={setCount} />
        </div>
      </figure>

      <div className="flex flex-col gap-6 bg-ink-deep p-5 text-white sm:p-8 [&_:focus-visible]:outline-white">
        <div>
          <label htmlFor="ambassador-count" className="text-sm font-bold tracking-[0.16em] text-brand-muted uppercase">
            Friends who register online
          </label>
          <div className="mt-3 flex items-center gap-3">
            <button
              type="button"
              onClick={() => setCount(Math.max(1, count - 1))}
              disabled={count === 1}
              aria-label="One fewer friend"
              className="grid size-11 shrink-0 place-items-center rounded-full border border-white/25 transition-colors hover:bg-white/10 disabled:opacity-40"
            >
              <Minus aria-hidden className="size-4" />
            </button>
            <input
              id="ambassador-count"
              type="range"
              min={1}
              max={LAST}
              value={count}
              onChange={(event) => setCount(Number(event.target.value))}
              aria-valuetext={`${countLabel} friends, ${rate}%`}
              className="h-11 min-w-0 flex-1 accent-brand-muted"
            />
            <button
              type="button"
              onClick={() => setCount(Math.min(LAST, count + 1))}
              disabled={count === LAST}
              aria-label="One more friend"
              className="grid size-11 shrink-0 place-items-center rounded-full border border-white/25 transition-colors hover:bg-white/10 disabled:opacity-40"
            >
              <Plus aria-hidden className="size-4" />
            </button>
          </div>
        </div>

        <output htmlFor="ambassador-count" aria-live="polite" className="block">
          <span className="flex items-baseline gap-3">
            <span className="text-6xl font-extrabold tracking-[-0.04em] sm:text-7xl">{rate}%</span>
            <span className="text-white/75">
              on each of your
              <br />
              {countLabel} {count === 1 ? 'referral' : 'referrals'}
            </span>
          </span>
          <span className="mt-5 block rounded-2xl bg-white/8 p-4">
            <span className="block text-sm text-white/70">Your total reward</span>
            <span className="mt-1 block text-2xl font-extrabold">
              {count === LAST ? `${multiple}× or more` : `${multiple}×`} the full fee
            </span>
            <span className="mt-1 block text-sm text-white/70">
              {countLabel} × {rate}% of the full registration fee
            </span>
          </span>
        </output>

        <p className="mt-auto text-sm leading-relaxed text-white/75">
          {next === undefined ? (
            <>You are at the top rate. Every new referral earns you {rate}% of the full fee.</>
          ) : (
            <>
              One more friend lifts you to <strong className="text-white">{next}%</strong>, on all {count + 1} of them.
            </>
          )}
        </p>
      </div>
    </div>
  );
}
