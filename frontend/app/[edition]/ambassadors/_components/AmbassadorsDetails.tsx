import { ArrowRight, KeyRound, LogIn, Share2, TrendingUp, UserPlus, Wallet } from 'lucide-react';

import { smoothPath } from '@/components/referral/curve';
import { AMBASSADOR_RATES } from '@/lib/referral';
import { LinkButton } from '@/ui/Button';
import { SectionHeading } from '@/ui/SectionHeading';

import { RewardCalculator } from './RewardCalculator';

// The proxy sends signed-out visitors to the login page and back here, so one link serves both.
const REFERRAL_TAB_HREF = '/dashboard/referral';
const SIGNUP_HREF = '/signup';

const MIN_RATE = AMBASSADOR_RATES[0];
const MAX_RATE = AMBASSADOR_RATES[AMBASSADOR_RATES.length - 1];
/** An illustrative discount for the fee comparison; any discount gives the same reward. */
const EXAMPLE_DISCOUNT = 40;

const STEPS = [
  {
    title: 'Get your code',
    text: 'Log in or sign up, then open the Referral tab of your dashboard.',
    Icon: KeyRound,
  },
  { title: 'Share it', text: 'Send your code or link to friends, classmates and fellow researchers.', Icon: Share2 },
  {
    title: 'They register online',
    text: 'Each online registration with your code is a successful referral.',
    Icon: UserPlus,
  },
  {
    title: 'Climb the curve',
    text: `Every referral raises your rate, up to ${MAX_RATE}% from ten on.`,
    Icon: TrendingUp,
  },
  { title: 'Get rewarded', text: 'Receive your reward based on your total successful referrals.', Icon: Wallet },
];

const SPARKLINE = smoothPath(
  AMBASSADOR_RATES.map((rate, index) => [
    (index / (AMBASSADOR_RATES.length - 1)) * 100,
    36 - ((rate - MIN_RATE) / (MAX_RATE - MIN_RATE)) * 32,
  ]),
);

function HeroReward() {
  return (
    <div className="rounded-3xl border border-white/15 bg-white/8 p-6 backdrop-blur-sm sm:p-7">
      <p className="text-sm font-bold tracking-[0.16em] text-brand-muted uppercase">Your reward</p>
      <p className="mt-3 flex items-baseline gap-3 font-extrabold tracking-[-0.04em]">
        <span className="text-4xl text-white/70">{MIN_RATE}%</span>
        <ArrowRight aria-label="up to" className="size-6 self-center text-brand-muted" />
        <span className="text-6xl">{MAX_RATE}%</span>
      </p>
      <svg viewBox="0 0 100 40" preserveAspectRatio="none" aria-hidden className="mt-5 h-20 w-full overflow-visible">
        <path d={`${SPARKLINE} L100,40 L0,40 Z`} className="fill-white/10" />
        <path
          d={SPARKLINE}
          fill="none"
          strokeWidth="2.5"
          strokeLinecap="round"
          vectorEffect="non-scaling-stroke"
          className="stroke-brand-soft"
        />
      </svg>
      <p className="mt-2 flex justify-between text-xs font-semibold text-white/60">
        <span>1 friend</span>
        <span>10+ friends</span>
      </p>
      <p className="mt-5 border-t border-white/15 pt-4 leading-relaxed text-white/80">
        of the <strong className="text-white">full registration fee</strong>, for every friend who registers online with
        your code.
      </p>
    </div>
  );
}

function FeeComparison() {
  return (
    <figure aria-label="How the reward base compares with the discounted price" className="space-y-5">
      <div>
        <p className="flex items-center justify-between gap-3 text-sm font-bold">
          <span className="text-ink">Full registration fee</span>
          <span className="shrink-0 rounded-full bg-brand-strong px-3 py-1 text-xs whitespace-nowrap text-white">
            Your reward base
          </span>
        </p>
        <div className="mt-2 h-12 rounded-xl bg-brand-strong" />
      </div>
      <div>
        <p className="flex items-center justify-between gap-3 text-sm font-bold">
          <span className="text-muted">What your friend pays after a discount</span>
          <span className="shrink-0 rounded-full border border-line px-3 py-1 text-xs whitespace-nowrap text-muted line-through">
            Not this
          </span>
        </p>
        <div className="mt-2 flex h-12 overflow-hidden rounded-xl border border-dashed border-line">
          <div className="bg-line" style={{ width: `${100 - EXAMPLE_DISCOUNT}%` }} />
          <div className="flex flex-1 items-center justify-center text-xs font-semibold text-muted">
            −{EXAMPLE_DISCOUNT}% discount
          </div>
        </div>
      </div>
    </figure>
  );
}

export function AmbassadorsDetails() {
  return (
    <>
      <header className="relative isolate overflow-hidden bg-ink-deep text-white edge-bottom [&_:focus-visible]:outline-white">
        <div aria-hidden className="absolute -top-40 -right-40 -z-10 size-[36rem] rounded-full bg-brand/30 blur-3xl" />
        <div className="mx-auto grid max-w-300 items-center gap-10 px-4 pt-[calc(var(--navbar-height)+2.5rem)] pb-[calc(var(--edge-size)+3rem)] md:px-6 lg:grid-cols-[3fr_2fr] lg:gap-14 lg:pt-[calc(var(--navbar-height)+4.5rem)]">
          <div>
            <p className="text-sm font-bold tracking-[0.16em] text-brand-muted uppercase">11th Winter Seminar Series</p>
            <h1 className="mt-3 text-5xl leading-none font-extrabold tracking-[-0.045em] sm:text-6xl xl:text-7xl">
              WSS Ambassadors
            </h1>
            <p className="mt-5 text-2xl font-bold text-brand-soft">Share Knowledge. Expand Horizons.</p>
            <p className="mt-4 max-w-xl text-lg leading-relaxed text-white/80">
              Invite your friends and peers to the 11th Winter Seminar Series with your referral code. Every one of them
              who registers online earns you a reward, and the more you invite, the higher it climbs.
            </p>
            <div className="mt-8 flex flex-wrap gap-3">
              <LinkButton href={REFERRAL_TAB_HREF} variant="light" size="lg">
                <KeyRound aria-hidden className="size-4" />
                Get your referral code
              </LinkButton>
              <LinkButton href="#ambassadors-rewards" variant="outline-light" size="lg">
                See the rewards
              </LinkButton>
            </div>
          </div>
          <HeroReward />
        </div>
      </header>

      <div className="mx-auto max-w-300 px-4 md:px-6">
        <section
          aria-labelledby="ambassadors-mission"
          className="grid items-start gap-5 border-b border-line py-12 md:grid-cols-[2fr_3fr] md:gap-12 md:py-20"
        >
          <SectionHeading id="ambassadors-mission" title="Knowledge grows when it is shared." />
          <div className="space-y-4 text-lg leading-relaxed text-muted [&_strong]:text-ink">
            <p>
              At WSS, we believe that access to knowledge and scientific dialogue should extend beyond geographical and
              institutional boundaries. Through the <strong>WSS Ambassadors Program</strong>, we invite you to join us
              in expanding this reach, connecting more curious minds, and making scientific exchange accessible to a
              wider community.
            </p>
            <p>
              As a WSS Ambassador, you can invite your friends and peers to participate in the{' '}
              <strong>11th Winter Seminar Series</strong> and become part of this shared mission.
            </p>
          </div>
        </section>

        <section aria-labelledby="ambassadors-rewards" className="py-12 md:py-20">
          <SectionHeading
            id="ambassadors-rewards"
            title="The more you share, the more you earn"
            lead={`Every successful online registration with your code earns you ${MIN_RATE}% to ${MAX_RATE}% of the original registration fee. Your rate rises with each referral, and faster the more people you bring.`}
          />
          <div className="mt-10">
            <RewardCalculator />
          </div>
          <div className="mt-6 grid gap-4 md:grid-cols-2">
            <p className="rounded-2xl bg-canvas p-5 leading-relaxed text-muted [&_strong]:text-ink">
              <strong>Your top rate counts for everyone.</strong> Your final rate applies to all your successful
              referrals, including those made before you reached it.
            </p>
            <p className="rounded-2xl bg-canvas p-5 leading-relaxed text-muted [&_strong]:text-ink">
              <strong>Only online registrations count</strong> as successful referrals, and your friend pays the same
              price as without your code.
            </p>
          </div>
        </section>

        <section
          aria-labelledby="ambassadors-fee"
          className="grid items-center gap-8 rounded-3xl border-2 border-brand bg-brand-soft p-6 sm:p-10 md:grid-cols-2 md:gap-12"
        >
          <div>
            <p className="text-sm font-bold tracking-[0.16em] text-brand-strong uppercase">Good to know</p>
            <h2 id="ambassadors-fee" className="mt-2 text-3xl font-extrabold tracking-tight text-ink sm:text-4xl">
              On the full fee, not the discounted price
            </h2>
            <p className="mt-4 text-lg leading-relaxed text-ink">
              All rewards are calculated on the{' '}
              <mark className="rounded bg-brand-strong box-decoration-clone px-1.5 font-extrabold text-white">
                full original registration fee, before any discount
              </mark>
              , regardless of the amount your friend actually paid.
            </p>
          </div>
          <FeeComparison />
        </section>

        <section aria-labelledby="ambassadors-steps" className="py-12 md:py-20">
          <SectionHeading
            id="ambassadors-steps"
            title="How it works"
            lead="Five steps from your code to your reward."
          />
          <div className="relative mt-10">
            <div aria-hidden className="absolute top-6 bottom-6 left-6 w-px bg-line lg:hidden" />
            <div aria-hidden className="absolute top-6 right-[10%] left-[10%] hidden h-px bg-line lg:block" />
            <ol role="list" className="relative grid gap-8 lg:grid-cols-5 lg:gap-6">
              {STEPS.map(({ title, text, Icon }, index) => (
                <li key={title} className="relative flex gap-4 lg:flex-col lg:items-center lg:text-center">
                  <span className="relative grid size-12 shrink-0 place-items-center rounded-full bg-brand-strong text-white ring-8 ring-surface">
                    <Icon aria-hidden className="size-5" />
                  </span>
                  <div>
                    <p className="text-sm font-bold text-brand-strong">Step {index + 1}</p>
                    <h3 className="mt-1 text-lg font-extrabold text-ink">{title}</h3>
                    <p className="mt-1 leading-relaxed text-muted">{text}</p>
                  </div>
                </li>
              ))}
            </ol>
          </div>
        </section>

        <section
          aria-labelledby="ambassadors-code"
          className="relative isolate mb-12 grid items-center gap-8 overflow-hidden rounded-3xl bg-ink-deep p-6 text-white sm:p-10 md:mb-20 lg:grid-cols-[3fr_2fr] [&_:focus-visible]:outline-white"
        >
          <div aria-hidden className="absolute -bottom-32 -left-32 -z-10 size-96 rounded-full bg-brand/30 blur-3xl" />
          <div>
            <h2 id="ambassadors-code" className="text-3xl font-extrabold tracking-tight sm:text-4xl">
              Where is my referral code?
            </h2>
            <p className="mt-3 text-lg leading-relaxed text-white/80">
              In your dashboard. Log in or create an account, then open the{' '}
              <strong className="text-white">Referral</strong> tab to copy your code and share link.
            </p>
            <p className="mt-6 font-bold text-brand-soft">
              More than an invitation. A contribution to the advancement of knowledge.
            </p>
          </div>
          <div className="flex flex-col gap-3 sm:flex-row lg:flex-col">
            <LinkButton href={REFERRAL_TAB_HREF} variant="light" size="lg">
              <LogIn aria-hidden className="size-4" />
              Log in to see your code
            </LinkButton>
            <LinkButton href={SIGNUP_HREF} variant="outline-light" size="lg">
              New here? Create an account
            </LinkButton>
          </div>
        </section>
      </div>
    </>
  );
}
