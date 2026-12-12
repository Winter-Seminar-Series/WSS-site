'use client';

import { ArrowDownRight, ArrowUpRight, CircleSlash, Mail } from 'lucide-react';
import { useRef } from 'react';

import { ModeChangeDialog } from '@/app/dashboard/register/_components/ModeChangeDialog';
import { formatToman } from '@/lib/digits';
import { CONTACT } from '@/lib/site';
import type { AttendanceMode } from '@/types/event.type';
import type { ModeChangeOption, ModeChangeQuote } from '@/types/mode-change.type';
import { Button } from '@/ui/Button';

interface Props {
  currentMode: AttendanceMode;
  modes: AttendanceMode[];
  options: ModeChangeOption[];
  /** Units of each add-on the participant holds, by add-on id. */
  heldAddons: Record<number, number>;
  defaultAccountHolder: string;
}

/** What the move costs: a label, and the amount in the same weight the other pickers give prices. */
function Price({ quote }: { quote: ModeChangeQuote }) {
  if (quote.amountDue > 0) {
    return (
      <p className="flex flex-wrap items-baseline gap-x-2">
        <span className="text-sm text-muted">Pay the difference</span>
        <span className="text-lg font-extrabold tracking-tight text-ink">{formatToman(quote.amountDue)}</span>
      </p>
    );
  }
  if (quote.refundAmount > 0) {
    return (
      <p className="flex flex-wrap items-baseline gap-x-2">
        <span className="text-sm text-muted">You get back</span>
        <span className="text-lg font-extrabold tracking-tight text-success">{formatToman(quote.refundAmount)}</span>
      </p>
    );
  }
  return <p className="text-sm text-muted">No payment needed</p>;
}

function AvailableOption({
  quote,
  currentMode,
  toMode,
  addonNames,
  heldAddons,
  defaultAccountHolder,
}: {
  quote: ModeChangeQuote;
  currentMode: AttendanceMode;
  toMode: AttendanceMode;
  addonNames: Record<number, string>;
  heldAddons: Record<number, number>;
  defaultAccountHolder: string;
}) {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const toName = toMode.name;
  const isUpgrade = quote.kind === 'upgrade';
  const Icon = isUpgrade ? ArrowUpRight : ArrowDownRight;
  const refunded = new Set(quote.addonRefunds.map((line) => line.addonId));
  const keptAddons = currentMode.addons
    .filter((addon) => (heldAddons[addon.id] ?? 0) > 0 && !refunded.has(addon.id))
    .map((addon) => ({ name: addon.name, quantity: heldAddons[addon.id] }));

  return (
    <li className="flex flex-wrap items-center gap-x-4 gap-y-3 rounded-2xl border border-line p-4 transition-colors hover:border-brand-muted">
      <span className="flex size-11 shrink-0 items-center justify-center rounded-full bg-brand-soft text-brand">
        <Icon className="size-5" aria-hidden />
      </span>
      <div className="flex min-w-0 grow basis-48 flex-col gap-1">
        <p className="font-bold text-ink">{isUpgrade ? `Upgrade to ${toName}` : `Switch to ${toName}`}</p>
        <Price quote={quote} />
      </div>
      <Button
        variant={isUpgrade ? 'primary' : 'outline'}
        className="max-sm:w-full"
        aria-haspopup="dialog"
        onClick={() => dialogRef.current?.showModal()}
      >
        {isUpgrade ? 'Upgrade' : 'Switch'}
      </Button>
      <ModeChangeDialog
        ref={dialogRef}
        quote={quote}
        fromName={currentMode.name}
        toName={toName}
        fromPrice={currentMode.price}
        toPrice={toMode.price}
        addonNames={addonNames}
        keptAddons={keptAddons}
        defaultAccountHolder={defaultAccountHolder}
      />
    </li>
  );
}

/** The other modes of attendance a registered participant can move to, each with its price, under their own. */
export function ModeChangeOptions({ currentMode, modes, options, heldAddons, defaultAccountHolder }: Props) {
  if (options.length === 0) return null;
  const byId = new Map(modes.map((mode) => [mode.id, mode]));
  const addonNames = Object.fromEntries(
    modes.flatMap((mode) => mode.addons.map((addon) => [addon.id, addon.name] as const)),
  );

  return (
    <section aria-labelledby="mode-change-title" className="mt-6 border-t border-line-soft pt-6">
      <h3 id="mode-change-title" className="text-lg font-bold text-ink">
        Change how you attend
      </h3>
      <p className="mt-1 text-[0.9375rem] text-muted">Possible until the edition starts.</p>
      <ul className="mt-4 flex flex-col gap-3">
        {options.map((option) => {
          const toMode = byId.get(option.toPlanId);
          if (!toMode) return null;
          const toName = toMode.name;
          if (option.status === 'available') {
            return (
              <AvailableOption
                key={option.toPlanId}
                quote={option.quote}
                currentMode={currentMode}
                toMode={toMode}
                addonNames={addonNames}
                heldAddons={heldAddons}
                defaultAccountHolder={defaultAccountHolder}
              />
            );
          }
          return (
            <li
              key={option.toPlanId}
              className="flex items-start gap-4 rounded-2xl border border-dashed border-line bg-canvas p-4"
            >
              <span className="flex size-11 shrink-0 items-center justify-center rounded-full bg-surface text-muted">
                <CircleSlash className="size-5" aria-hidden />
              </span>
              <div className="min-w-0">
                <p className="font-bold text-ink">{toName}</p>
                <p className="mt-1 text-sm text-muted">{option.reason}</p>
                {option.contactSupport && (
                  <a
                    href={`mailto:${CONTACT.email}?subject=${encodeURIComponent(`Change my registration to ${toName}`)}`}
                    className="mt-2 inline-flex min-h-11 items-center gap-2 font-semibold text-brand-strong underline-offset-4 hover:underline"
                  >
                    <Mail className="size-4" aria-hidden />
                    Email {CONTACT.email}
                  </a>
                )}
              </div>
            </li>
          );
        })}
      </ul>
    </section>
  );
}
