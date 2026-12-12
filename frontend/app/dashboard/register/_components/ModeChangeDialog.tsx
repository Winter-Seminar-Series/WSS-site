'use client';

import { ArrowRight, CreditCard, Info, LoaderCircle, Lock } from 'lucide-react';
import { useActionState, useState } from 'react';
import type { Ref } from 'react';

import { changeModeAction } from '@/actions/mode-change.actions';
import type { ModeChangeState } from '@/actions/mode-change.actions';
import { CARD_DIGITS, IBAN_DIGITS, cardBank, groupDigits, normalizeCardNumber, normalizeIban } from '@/lib/bank';
import { formatToman } from '@/lib/digits';
import type { ModeChangeQuote } from '@/types/mode-change.type';
import { Alert } from '@/ui/Alert';
import { buttonClasses } from '@/ui/Button';
import { Dialog } from '@/ui/Dialog';
import { Field, TextField, inputClasses } from '@/ui/FormField';
import { ValidatedForm, useFieldErrors } from '@/ui/ValidatedForm';

interface Held {
  name: string;
  quantity: number;
}

interface Props {
  ref: Ref<HTMLDialogElement>;
  quote: ModeChangeQuote;
  fromName: string;
  toName: string;
  /** Today's list prices (Toman): when the amount differs from their gap, the original discount is at work. */
  fromPrice: number;
  toPrice: number;
  /** Add-on id → name, for the refund lines. */
  addonNames: Record<number, string>;
  /** Add-ons of the current plan that stay with the participant (and are not refunded). */
  keptAddons: Held[];
  /** The participant's own name: the account is usually theirs. */
  defaultAccountHolder: string;
}

const INITIAL_STATE: ModeChangeState = {};

/** A bank field that checks itself once the participant leaves it, and shows the server's verdict after a submit. */
function BankNumberField({
  name,
  label,
  digits,
  prefix,
  hint,
  autoComplete,
  isValid,
  invalidMessage,
  defaultValue,
}: {
  name: string;
  label: string;
  digits: number;
  prefix?: string;
  hint: (value: string) => string | null;
  autoComplete?: string;
  isValid: (value: string) => boolean;
  invalidMessage: string;
  defaultValue: string;
}) {
  const serverError = useFieldErrors(name);
  const [value, setValue] = useState(groupDigits(defaultValue, digits));
  const [touched, setTouched] = useState(false);
  const typed = value.replace(/\s/g, '').length;
  const localError = touched && typed > 0 && !isValid(value) ? [invalidMessage] : undefined;
  const error = localError ?? serverError;
  const valid = typed === digits && isValid(value);
  const hintText = hint(value);

  return (
    <Field label={label} htmlFor={name} required error={error}>
      <div className="relative">
        {prefix && (
          <span
            className="pointer-events-none absolute inset-y-0 start-4 flex items-center text-base font-bold text-muted"
            aria-hidden
          >
            {prefix}
          </span>
        )}
        <input
          id={name}
          name={name}
          value={value}
          onChange={(event) => {
            setValue(groupDigits(event.target.value, digits));
            // Re-checks only from the next blur, so a half-typed number is never called wrong.
            setTouched(false);
          }}
          onBlur={() => setTouched(true)}
          inputMode="numeric"
          autoComplete={autoComplete ?? 'off'}
          spellCheck={false}
          dir="ltr"
          required
          aria-invalid={error ? true : undefined}
          aria-describedby={error ? `${name}-error` : `${name}-hint`}
          className={`${inputClasses} tracking-wide lining-nums tabular-nums aria-invalid:border-danger aria-invalid:focus:shadow-danger/15 ${prefix ? 'ps-11' : ''} ${valid ? 'border-success/60' : ''}`}
        />
      </div>
      {!error && (
        <p id={`${name}-hint`} className="mt-2 flex min-h-5 items-center gap-1.5 text-sm text-muted">
          {hintText ?? `${typed} of ${digits} digits`}
        </p>
      )}
    </Field>
  );
}

/** A downgrade cannot be undone: the participant confirms they know before it applies. */
function Acknowledgement({
  fromName,
  disabled,
  defaultChecked,
}: {
  fromName: string;
  disabled: boolean;
  /** Ticked before a submit that failed: React resets the form after an action, so it is restored from the echo. */
  defaultChecked: boolean;
}) {
  const error = useFieldErrors('acknowledged');
  return (
    <div className="flex flex-col gap-2">
      <label
        className={`flex cursor-pointer items-start gap-3 rounded-2xl border p-4 text-[0.9375rem] transition-colors has-checked:border-brand has-checked:bg-brand-soft ${error ? 'border-danger' : 'border-line'}`}
      >
        <input
          type="checkbox"
          name="acknowledged"
          required
          defaultChecked={defaultChecked}
          disabled={disabled}
          aria-invalid={error ? true : undefined}
          aria-describedby={error ? 'acknowledged-error' : undefined}
          className="mt-0.5 size-5 shrink-0 accent-brand"
        />
        <span>
          <span className="font-semibold text-ink">I understand this takes effect right away.</span>{' '}
          <span className="text-muted">
            My {fromName.toLowerCase()} place goes to someone else, and I cannot upgrade this registration again.
          </span>
        </span>
      </label>
      {error && (
        <p id="acknowledged-error" className="text-sm font-medium text-danger">
          {error.join(' ')}
        </p>
      )}
    </div>
  );
}

export function ModeChangeDialog({
  ref,
  quote,
  fromName,
  toName,
  fromPrice,
  toPrice,
  addonNames,
  keptAddons,
  defaultAccountHolder,
}: Props) {
  const [state, formAction, pending] = useActionState(async (prev: ModeChangeState, formData: FormData) => {
    const next = await changeModeAction(prev, formData);
    // Full navigation: the bank is another site, and an applied change must reload every tab's data.
    if (next.redirectUrl) window.location.assign(next.redirectUrl);
    return next;
  }, INITIAL_STATE);

  const leaving = Boolean(state.redirectUrl);
  const busy = pending || leaving;
  const isUpgrade = quote.kind === 'upgrade';
  const addonRefundTotal = quote.addonRefunds.reduce((sum, line) => sum + line.amount, 0);
  const modeRefund = quote.refundAmount - addonRefundTotal;
  const id = `mode-change-${quote.toPlanId}`;
  const title = isUpgrade ? `Upgrade to ${toName}` : `Switch to ${toName}`;

  const submitLabel = leaving
    ? quote.amountDue > 0
      ? 'Opening the bank…'
      : 'Applying…'
    : quote.amountDue > 0
      ? `Pay ${formatToman(quote.amountDue)}`
      : isUpgrade
        ? `Upgrade to ${toName}`
        : `Switch to ${toName}`;

  return (
    <Dialog
      ref={ref}
      id={id}
      title={title}
      dismissible={!busy}
      description={
        <span className="inline-flex flex-wrap items-center gap-x-2 gap-y-1">
          <span className="font-semibold text-ink">{fromName}</span>
          <ArrowRight className="size-4 shrink-0" aria-label="to" />
          <span className="font-semibold text-ink">{toName}</span>
        </span>
      }
    >
      <ValidatedForm state={state} action={formAction} className="flex flex-col gap-6">
        <input type="hidden" name="plan" value={quote.toPlanId} />
        {quote.needsRefundDetails && <input type="hidden" name="refund" value="on" />}

        {/* What it costs, line by line, ending in the one number that matters. */}
        <section aria-labelledby={`${id}-summary`} className="rounded-2xl bg-canvas p-4 md:p-5">
          <h3 id={`${id}-summary`} className="sr-only">
            Summary
          </h3>
          <dl className="flex flex-col gap-2.5 text-[0.9375rem]">
            {quote.amountDue > 0 ? (
              <div className="flex items-baseline justify-between gap-4">
                <dt className="text-muted">Difference between the plans</dt>
                <dd className="font-semibold whitespace-nowrap text-ink lining-nums tabular-nums">
                  {formatToman(quote.amountDue)}
                </dd>
              </div>
            ) : (
              modeRefund > 0 && (
                <div className="flex items-baseline justify-between gap-4">
                  <dt className="text-muted">Difference between the plans</dt>
                  <dd className="font-semibold whitespace-nowrap text-ink lining-nums tabular-nums">
                    {formatToman(modeRefund)}
                  </dd>
                </div>
              )
            )}
            {quote.addonRefunds.map((line) => (
              <div key={line.addonId} className="flex items-baseline justify-between gap-4">
                <dt className="text-muted">
                  {addonNames[line.addonId] ?? 'Add-on'}
                  {line.quantity > 1 && ` × ${line.quantity}`} <span className="text-sm">(removed)</span>
                </dt>
                <dd className="font-semibold whitespace-nowrap text-ink lining-nums tabular-nums">
                  {formatToman(line.amount)}
                </dd>
              </div>
            ))}
            <div className="mt-1 flex items-baseline justify-between gap-4 border-t border-line pt-3.5">
              <dt className="font-bold text-ink">
                {quote.amountDue > 0 ? 'You pay' : quote.refundAmount > 0 ? 'You get back' : 'Cost'}
              </dt>
              <dd
                className={`text-2xl font-extrabold tracking-tight whitespace-nowrap ${quote.refundAmount > 0 ? 'text-success' : 'text-ink'}`}
              >
                {quote.amountDue > 0
                  ? formatToman(quote.amountDue)
                  : quote.refundAmount > 0
                    ? formatToman(quote.refundAmount)
                    : 'Free'}
              </dd>
            </div>
          </dl>
          {isUpgrade && quote.amountDue > 0 && quote.amountDue !== toPrice - fromPrice && (
            <p className="mt-3 text-sm text-muted">The discount you registered with is applied to the difference.</p>
          )}
        </section>

        {keptAddons.length > 0 && (
          <p className="flex items-start gap-2.5 text-[0.9375rem] text-muted">
            <Info className="mt-0.5 size-4.5 shrink-0 text-brand" aria-hidden />
            <span>
              You keep{' '}
              {keptAddons.map((addon, index) => (
                <span key={addon.name}>
                  {index > 0 && (index === keptAddons.length - 1 ? ' and ' : ', ')}
                  <span className="font-semibold text-ink">
                    {addon.name}
                    {addon.quantity > 1 && ` × ${addon.quantity}`}
                  </span>
                </span>
              ))}
              {isUpgrade ? '.' : ', without a refund.'}
            </span>
          </p>
        )}

        {quote.needsRefundDetails && (
          // The legend stays out of the flex flow (browsers lay legends out on their own), so it heads the group cleanly.
          <fieldset disabled={busy} aria-describedby={`${id}-refund-description`}>
            <legend className="text-lg font-bold tracking-tight text-ink">Where should we send your refund?</legend>
            <p id={`${id}-refund-description`} className="mt-1 text-[0.9375rem] text-muted">
              An organiser transfers{' '}
              <span className="font-semibold whitespace-nowrap text-ink">{formatToman(quote.refundAmount)}</span> to
              this account by hand. We use these details for this refund only.
            </p>
            <div className="mt-5 flex flex-col gap-5">
              <BankNumberField
                name="refundCardNumber"
                label="Card number"
                digits={CARD_DIGITS}
                autoComplete="cc-number"
                defaultValue={state.values?.refundCardNumber ?? ''}
                isValid={(value) => normalizeCardNumber(value) !== null}
                invalidMessage="This card number is not valid. Check it for a typo."
                hint={(value) => {
                  const bank = cardBank(value);
                  return bank && `${bank} card`;
                }}
              />
              <BankNumberField
                name="refundIban"
                label="IBAN (Sheba)"
                digits={IBAN_DIGITS}
                prefix="IR"
                defaultValue={state.values?.refundIban ?? ''}
                isValid={(value) => normalizeIban(value) !== null}
                invalidMessage="This IBAN is not valid. Check the 24 digits for a typo."
                hint={() => null}
              />
              <TextField
                label="Account holder’s name"
                name="refundAccountHolder"
                autoComplete="cc-name"
                maxLength={100}
                required
                hint="As registered at the bank. It must match the card and the IBAN."
                defaultValue={state.values?.refundAccountHolder ?? defaultAccountHolder}
              />
            </div>
          </fieldset>
        )}

        {!isUpgrade && (
          <>
            <input type="hidden" name="confirm" value="on" />
            <Acknowledgement fromName={fromName} disabled={busy} defaultChecked={state.values?.acknowledged === 'on'} />
          </>
        )}

        {state.error && <Alert tone="error">{state.error}</Alert>}

        {/* Pinned to the dialog's bottom edge, so the action stays in reach however long the form is. */}
        <div className="sticky -bottom-5 z-10 -mx-5 -mb-5 flex flex-col gap-2 border-t border-line-soft bg-surface px-5 py-4 md:-bottom-6 md:-mx-7 md:-mb-6 md:px-7">
          <div className="flex flex-col-reverse gap-2 sm:flex-row sm:items-center sm:justify-end">
            <button
              type="button"
              disabled={busy}
              onClick={(event) => event.currentTarget.closest('dialog')?.close()}
              className={buttonClasses('ghost')}
            >
              Cancel
            </button>
            <button type="submit" disabled={busy} aria-busy={busy} className={buttonClasses('primary', 'lg')}>
              {busy ? (
                <LoaderCircle className="size-5 animate-spin" aria-hidden />
              ) : quote.amountDue > 0 ? (
                <Lock className="size-4.5" aria-hidden />
              ) : (
                quote.needsRefundDetails && <CreditCard className="size-4.5" aria-hidden />
              )}
              {submitLabel}
            </button>
          </div>
          {quote.amountDue > 0 && (
            <p className="text-center text-sm text-muted sm:text-end">
              You pay on the bank’s page. Your registration changes as soon as the payment is confirmed.
            </p>
          )}
        </div>
      </ValidatedForm>
    </Dialog>
  );
}
