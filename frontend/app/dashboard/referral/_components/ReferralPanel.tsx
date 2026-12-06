import { CopyButton } from '@/components/dashboard/CopyButton';
import { referralLink } from '@/lib/referral';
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

      <Panel id="referral-count" title="Your referrals">
        <p className="flex items-baseline gap-3">
          <span className="text-4xl font-extrabold tracking-tight text-ink">{referral.referredCount}</span>
          <span className="text-[0.9375rem] font-semibold text-muted">
            {countLabel(referral.referredCount, editionLabel)}
          </span>
        </p>
      </Panel>
    </div>
  );
}
